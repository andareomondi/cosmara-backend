from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.cars.models import Car
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.partners.models import PartnerApplication
from apps.storage.backends import backend
from apps.storage.services import promote_to_public


def _years_ago(d, years):
    try:
        return d.replace(year=d.year - years)
    except ValueError:  # 29 Feb in a non-leap year
        return d.replace(year=d.year - years, day=28)


def submit(application):
    """Draft to submitted. Checks every field the rules require."""
    from django.conf import settings

    if application.status != "draft":
        raise BusinessError("Only a draft application can be submitted.", code="invalid_state")
    errors = {}
    for field in ("first_name", "last_name", "phone", "email"):
        if not getattr(application, field):
            errors[field] = ["This field is required."]
    if application.date_of_birth is None:
        errors["date_of_birth"] = ["This field is required."]
    elif application.date_of_birth > _years_ago(date.today(), settings.MIN_PARTNER_AGE_YEARS):
        errors["date_of_birth"] = [f"You must be at least {settings.MIN_PARTNER_AGE_YEARS} years old."]
    if not application.agreed_to_review:
        errors["agreed_to_review"] = ["You must agree to the review terms."]
    cars = list(application.cars.all())
    if len(cars) != application.car_count or not cars:
        errors["cars"] = ["Add a submission for each car."]
    for i, car in enumerate(cars, 1):
        for field in ("manufacturer", "model", "car_type", "transmission", "fuel"):
            if not getattr(car, field):
                errors[f"car_{i}_{field}"] = ["This field is required."]
        if not car.year or not car.seats or not car.payout_per_day:
            errors[f"car_{i}"] = ["Year, seats and payout are required."]
        if len(car.photo_keys) < settings.MIN_CAR_PHOTOS:
            errors[f"car_{i}_photos"] = [f"Add at least {settings.MIN_CAR_PHOTOS} photos."]
    if errors:
        raise BusinessError("Please fix the highlighted fields.", code="validation_error", fields=errors)
    with transaction.atomic():
        application.status = "submitted"
        application.submitted_at = timezone.now()
        application.save(update_fields=["status", "submitted_at", "updated_at"])
        record("partner.submitted", "partner_application", application.id, actor=application.user)
    notify_parties(
        key=f"partner:{application.id}:submitted", event="Partner application", subject="New partner application",
        message="A partner application has been submitted for review.",
        facts=[("Name", f"{application.first_name} {application.last_name}"), ("Cars", len(cars))],
        customer={"name": application.first_name, "email": application.email, "phone": application.phone},
    )
    return application


def approve(actor, application, prices):
    """prices: {car_submission_id: payout_per_day}. Falls back to the submitted payout."""
    if application.status != "submitted":
        raise BusinessError("Only a submitted application can be approved.", code="invalid_state")
    with transaction.atomic():
        application = PartnerApplication.objects.select_for_update().get(pk=application.pk)
        for sub in application.cars.all():
            price = prices.get(str(sub.id), sub.payout_per_day)
            if price is None or price <= 0:
                raise BusinessError("Each car needs a daily payout above zero.", code="invalid_payout")
            public_keys = [promote_to_public(k, "cars") for k in sub.photo_keys]
            car = Car.objects.create(
                partner=application.user,
                name=f"{sub.manufacturer} {sub.model}".strip(), model=sub.model, year=sub.year,
                type=sub.car_type, transmission=sub.transmission, fuel=sub.fuel, seats=sub.seats,
                partner_payout_per_day=price, price=price,
                image=backend().public_url(public_keys[0]) if public_keys else "",
                images=[backend().public_url(k) for k in public_keys],
            )
            sub.approved_car = car
            sub.save(update_fields=["approved_car", "updated_at"])
        application.status = "approved"
        application.reviewed_at = timezone.now()
        application.reviewed_by = actor
        application.save(update_fields=["status", "reviewed_at", "reviewed_by", "updated_at"])
        record("partner.approved", "partner_application", application.id, actor=actor)
    return application


def reject(actor, application, notes=""):
    if application.status != "submitted":
        raise BusinessError("Only a submitted application can be rejected.", code="invalid_state")
    application.status = "rejected"
    application.reviewed_at = timezone.now()
    application.reviewed_by = actor
    application.review_notes = notes[:2000]
    application.save(update_fields=["status", "reviewed_at", "reviewed_by", "review_notes", "updated_at"])
    record("partner.rejected", "partner_application", application.id, actor=actor)
    return application
