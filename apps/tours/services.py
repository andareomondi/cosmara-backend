from django.conf import settings
from django.db import transaction

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.tours.models import TourRequest


def create_request(tour, **data):
    with transaction.atomic():
        req = TourRequest.objects.create(tour=tour, **data)
        record("tour.requested", "tour_request", req.id)
    notify_parties(
        key=f"tour:{req.id}:new", event="New tour request", subject="New tour request",
        message=f"A new request for {tour.title} has come in.",
        facts=[("Tour", tour.title), ("Name", req.name), ("Travel date", str(req.travel_date)),
               ("Party size", req.party_size)],
        customer={"name": req.name, "email": req.email, "phone": req.phone},
    )
    return req


def reserve_payment(req):
    """Only a request awaiting payment with a final amount can be paid, with at most three attempts."""
    with transaction.atomic():
        req = TourRequest.objects.select_for_update().get(pk=req.pk)
        if req.status != "awaiting_payment" or req.final_amount is None:
            raise BusinessError("This tour request is not ready for payment.", code="not_payable")
        if req.payment_status not in ("not_started", "failed"):
            raise BusinessError("A payment for this request is already in progress or complete.", code="payment_state")
        if req.payment_attempts >= settings.MAX_PAYMENT_ATTEMPTS:
            raise BusinessError("No payment attempts remain. Please contact us.", code="attempts_exhausted")
        req.payment_attempts += 1
        req.payment_status = "pending"
        req.save(update_fields=["payment_attempts", "payment_status", "updated_at"])
    return req
