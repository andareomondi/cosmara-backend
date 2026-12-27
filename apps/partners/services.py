from datetime import date

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.cars.models import Car
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.partners.models import PartnerApplication, PartnerCarSubmission
from apps.storage.backends import backend
from apps.storage.services import PARTNER_PRIVATE_PREFIX, promote_to_public

MAX_PHOTOS_PER_CAR = 30
CAR_FIELDS = ("manufacturer", "model", "type", "transmission", "fuel")


def open_draft(user):
    """The applicant's editable draft. A rejected application can be reopened as a new draft."""
    app = PartnerApplication.objects.filter(user=user).order_by("-created_at").first()
    if app and app.status in ("submitted", "approved"):
        raise BusinessError("Your request is already with our team. You can't change it now.", code="locked")
    if app is None or app.status == "rejected":
        app = PartnerApplication.objects.create(user=user, email=user.email)
    return app


def save_personal(user, first_name, last_name, date_of_birth, phone, car_count):
    app = open_draft(user)
    if date_of_birth > _years_ago(date.today(), settings.MIN_PARTNER_AGE_YEARS):
        raise BusinessError(f"You must be at least {settings.MIN_PARTNER_AGE_YEARS} years old.", code="too_young",
                            fields={"date_of_birth": ["You must be at least 18 years old."]})
    app.first_name, app.last_name = first_name.strip(), last_name.strip()
    app.date_of_birth, app.phone, app.car_count = date_of_birth, phone, car_count
    app.email = user.email
    app.current_step = 2
    app.save()
    app.cars.filter(position__gt=car_count).delete()
    return app


def save_car(user, position, data):
    app = open_draft(user)
    if not 1 <= position <= app.car_count:
        raise BusinessError("That car position is outside your application.", code="invalid_position")
    car, _ = PartnerCarSubmission.objects.get_or_create(application=app, position=position)
    for k, v in data.items():
        setattr(car, k, v)
    car.save()
    app.current_step = 2
    app.save(update_fields=["current_step", "updated_at"])
    return car


def save_car_photos(user, position, keys):
    app = open_draft(user)
    car = PartnerCarSubmission.objects.filter(application=app, position=position).first()
    if car is None:
        raise BusinessError("Save the car details before adding photos.", code="car_missing")
    if len(keys) > MAX_PHOTOS_PER_CAR:
        raise BusinessError(f"A car can have up to {MAX_PHOTOS_PER_CAR} photos.", code="too_many_photos")
    if any(not k.startswith(PARTNER_PRIVATE_PREFIX + "/") for k in keys):
        raise BusinessError("Upload photos through the photo upload step.", code="invalid_photo")
    car.images = list(keys)
    car.save(update_fields=["images", "updated_at"])
    return car


def set_step(user, step):
    app = open_draft(user)
    app.current_step = step
    app.save(update_fields=["current_step", "updated_at"])
    return app


def submit(user, agreed):
    if agreed is not True:
        raise BusinessError("Tick the box to submit your request for review.", code="agreement_required")
    app = open_draft(user)
    errors = {}
    for field in ("first_name", "last_name", "phone", "email"):
        if not getattr(app, field):
            errors[field] = ["This field is required."]
    if app.date_of_birth is None:
        errors["date_of_birth"] = ["This field is required."]
    elif app.date_of_birth > _years_ago(date.today(), settings.MIN_PARTNER_AGE_YEARS):
        errors["date_of_birth"] = ["You must be at least 18 years old."]
    cars = list(app.cars.all())
    if len(cars) != app.car_count:
        errors["cars"] = [f"Add details for all {app.car_count} cars."]
    for car in cars:
        p = f"car_{car.position}"
        for field in CAR_FIELDS:
            if not getattr(car, field):
                errors[f"{p}_{field}"] = ["This field is required."]
        if not car.year or not car.seats or not car.payout_per_day:
            errors[p] = ["Year, seats and payout are required."]
        if len(car.images) < settings.MIN_CAR_PHOTOS:
            errors[f"{p}_photos"] = [f"Add at least {settings.MIN_CAR_PHOTOS} photos."]
    if errors:
        raise BusinessError("Please fix the highlighted fields.", code="validation_error", fields=errors)
    with transaction.atomic():
        app.agreed_to_review = True
        app.status = "submitted"
        app.submitted_at = timezone.now()
        app.save()
        record("partner.submitted", "partner_application", app.id, actor=user)
    notify_parties(
        key=f"partner-submitted:{app.id}", event="Partner request received",
        subject="We received your car partner request",
        message="Our team will review your cars. Nothing is listed until it is approved.",
        facts=[("Reference", str(app.id)[:8].upper()), ("Cars", len(cars))],
        customer={"name": app.first_name, "email": app.email, "phone": app.phone},
    )
    return app


def approve(actor, app, prices):
    """prices: {str(car_submission_id): daily rate}. Falls back to the partner's payout."""
    if app.status != "submitted":
        raise BusinessError("Only a submitted application can be approved.", code="invalid_state")
    listed = []
    with transaction.atomic():
        app = PartnerApplication.objects.select_for_update().get(pk=app.pk)
        for sub in app.cars.all():
            rate = prices.get(str(sub.pk), sub.payout_per_day)
            if rate is None or float(rate) <= 0:
                raise BusinessError("Each car needs a daily rate above zero.", code="invalid_rate")
            public = [promote_to_public(k, "cars") for k in sub.images]
            car = Car.objects.create(
                partner=app.user, name=sub.manufacturer, model=sub.model, year=sub.year, type=sub.type,
                transmission=sub.transmission, fuel=sub.fuel, seats=sub.seats, price=rate,
                partner_payout_per_day=sub.payout_per_day, fuel_consumption=sub.fuel_consumption,
                features=sub.features, description=sub.description,
                image=backend().public_url(public[0]) if public else "",
                images=[backend().public_url(k) for k in public],
            )
            sub.approved_car = car
            sub.save(update_fields=["approved_car", "updated_at"])
            listed.append(str(car))
        app.status = "approved"
        app.reviewed_at = timezone.now()
        app.reviewed_by = actor
        app.save()
        record("partner.approved", "partner_application", app.id, actor=actor, cars=len(listed))
    _decision_email(app, "approved", notes="")
    return app, listed


def reject(actor, app, notes=""):
    if app.status != "submitted":
        raise BusinessError("Only a submitted application can be rejected.", code="invalid_state")
    app.status = "rejected"
    app.reviewed_at = timezone.now()
    app.reviewed_by = actor
    app.review_notes = notes.strip()[:2000]
    app.save()
    record("partner.rejected", "partner_application", app.id, actor=actor)
    _decision_email(app, "rejected", notes=app.review_notes)
    return app


def _decision_email(app, decision, notes):
    subject = "Your cars are approved for hire" if decision == "approved" \
        else "Update on your car partner request"
    facts = [("Reference", str(app.id)[:8].upper()), ("Decision", decision)]
    if notes:
        facts.append(("Note", notes))
    notify_parties(key=f"partner-decision:{app.id}:{decision}", event=f"Partner request {decision}",
                   subject=subject, message="Our team has reviewed your request.", facts=facts,
                   customer={"name": app.first_name, "email": app.email, "phone": app.phone})


def _years_ago(d, years):
    try:
        return d.replace(year=d.year - years)
    except ValueError:
        return d.replace(year=d.year - years, day=28)
