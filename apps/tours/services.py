from datetime import date

from django.db import transaction

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.tours.models import Tour, TourRequest


def _team(req, subject, key):
    notify_parties(key=key, event=subject, subject=subject, message=f"{req.tour_title}",
                   facts=[("Tour", req.tour_title), ("Travel date", str(req.travel_date)),
                          ("Group size", req.group_size), ("Notes", req.customer_notes or "-")],
                   customer={"name": req.contact_name, "email": req.contact_email, "phone": req.contact_phone})


def create_request(user, tour_slug, **data):
    tour = Tour.objects.filter(slug=tour_slug, is_active=True).first()
    if tour is None:
        raise BusinessError("That tour is no longer available.", code="tour_unavailable")
    if data["travel_date"] <= date.today():
        raise BusinessError("Choose a future travel date.", code="invalid_date",
                            fields={"travel_date": ["Choose a future travel date."]})
    with transaction.atomic():
        req = TourRequest.objects.create(tour=tour, tour_title=tour.title, customer=user, **data)
        record("tour.requested", "tour_request", req.id, actor=user)
    _team(req, f"New tour request: {tour.title}", f"tour-new:{req.id}")
    notify_parties(key=f"tour-request-received:{req.id}", event="Tour request received",
                   subject="We received your tour request",
                   message="No booking or payment has been made yet. We will be in touch.",
                   facts=[("Tour", tour.title), ("Travel date", str(req.travel_date))],
                   customer={"name": req.contact_name, "email": req.contact_email, "phone": req.contact_phone})
    return req


LOCKED_PAYMENT = ("pending", "paid")


def staff_update_details(actor, req, itinerary_details, admin_notes, final_amount, ready_for_payment):
    if req.status in ("paid", "declined", "cancelled") or req.payment_status in LOCKED_PAYMENT:
        raise BusinessError("This request can no longer be edited.", code="locked")
    if ready_for_payment:
        if len((itinerary_details or "").strip()) < 10:
            raise BusinessError("Add the itinerary before requesting payment.", code="itinerary_required")
        if not final_amount or final_amount < 1:
            raise BusinessError("Set a final amount before requesting payment.", code="amount_required")
    elif final_amount not in (None, 0) and final_amount < 1:
        raise BusinessError("The final amount must be a whole number of at least 1.", code="invalid_amount")
    if req.status == "new" and not ready_for_payment:
        next_status = "contacted"
    elif ready_for_payment:
        next_status = "awaiting_payment"
    else:
        next_status = req.status
    req.itinerary_details = itinerary_details
    req.admin_notes = admin_notes
    req.final_amount = final_amount or None
    req.status = next_status
    req.payment_failure_reason = ""
    req.save()
    record("tour.details_updated", "tour_request", req.id, actor=actor, status=next_status)
    return req


def staff_set_status(actor, req, status):
    if status not in ("contacted", "declined", "cancelled"):
        raise BusinessError("Choose contacted, declined or cancelled.", code="invalid_status")
    if req.status not in ("new", "contacted", "awaiting_payment") or req.payment_status in LOCKED_PAYMENT:
        raise BusinessError("This request can no longer change status.", code="invalid_transition")
    req.status = status
    req.save(update_fields=["status", "updated_at"])
    record("tour.status_changed", "tour_request", req.id, actor=actor, status=status)
    return req


def tour_paid(req, payment):
    with transaction.atomic():
        req = TourRequest.objects.select_for_update().get(pk=req.pk)
        if req.payment_status == "paid":
            return
        req.payment_status = "paid"
        req.status = "paid"
        req.paid_amount = payment.amount
        req.payment_failure_reason = ""
        req.save()
    _team(req, f"Tour paid: {req.tour_title}", f"tour-paid:{req.id}")


def tour_failed(req, payment, reason):
    TourRequest.objects.filter(pk=req.pk).exclude(payment_status="paid").update(
        payment_status="failed", payment_failure_reason=reason[:500])
