from django.conf import settings
from django.db import transaction

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties
from apps.weddings.models import WeddingEventRequest


def create_request(**data):
    with transaction.atomic():
        req = WeddingEventRequest.objects.create(**data)
        record("wedding.requested", "wedding_request", req.id)
    notify_parties(
        key=f"wedding:{req.id}:new", event="New event enquiry", subject="New event enquiry",
        message="A new event enquiry has come in.",
        facts=[("Name", req.name), ("Event", req.event_type), ("Date", str(req.event_date)),
               ("Guests", req.guest_count or "-"), ("Location", req.location or "-")],
        customer={"name": req.name, "email": req.email, "phone": req.phone},
    )
    return req


def reserve_payment(req):
    """Only a request with an agreed quote can be paid, and at most three attempts are allowed."""
    with transaction.atomic():
        req = WeddingEventRequest.objects.select_for_update().get(pk=req.pk)
        if req.status != "quoted" or req.quote_amount is None:
            raise BusinessError("This request does not have a quote ready to pay.", code="not_payable")
        if req.payment_status not in ("not_started", "failed"):
            raise BusinessError("A payment for this request is already in progress or complete.", code="payment_state")
        if req.payment_attempts >= settings.MAX_PAYMENT_ATTEMPTS:
            raise BusinessError("No payment attempts remain. Please contact us.", code="attempts_exhausted")
        req.payment_attempts += 1
        req.payment_status = "pending"
        req.save(update_fields=["payment_attempts", "payment_status", "updated_at"])
    return req
