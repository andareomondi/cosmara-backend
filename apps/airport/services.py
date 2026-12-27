from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.airport.models import AirportPickup, AirportPickupRate
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties

# Staff moves for a PAID pickup. Rejecting or cancelling a paid pickup does not refund automatically.
STAFF_TRANSITIONS = {
    "requested": {"accepted", "rejected"},
    "accepted": {"in_progress", "cancelled"},
    "in_progress": {"completed"},
}


def _notify(pickup, subject, message, key):
    customer = pickup.customer
    notify_parties(
        key=key, event=subject, subject=subject, message=message,
        facts=[
            ("Reference", str(pickup.id)[:8].upper()),
            ("Route", f"{pickup.airport_name} to {pickup.destination}"),
            ("Arrival", f"{timezone.localtime(pickup.arrival_at):%d %b %Y %H:%M}"),
            ("Passengers", pickup.passenger_count),
            ("Fare", f"KES {pickup.fare_amount:,}"),
            ("Status", pickup.status.replace("_", " ")),
        ],
        customer={"name": customer.full_name, "email": customer.email, "phone": customer.phone},
    )


def create_pickup(user, rate_id, arrival_at, passenger_count, contact_phone, flight_number="",
                  luggage_count=0, customer_notes=""):
    if arrival_at <= timezone.now():
        raise BusinessError("Choose an arrival time in the future.", code="invalid_arrival",
                            fields={"arrival_at": ["Choose an arrival time in the future."]})
    rate = AirportPickupRate.objects.filter(pk=rate_id, is_active=True).first()
    if rate is None:
        raise BusinessError("That airport route is no longer available.", code="rate_unavailable")
    with transaction.atomic():
        pickup = AirportPickup.objects.create(
            customer=user, rate=rate, airport_code=rate.airport_code, airport_name=rate.airport_name,
            destination=rate.destination, fare_amount=rate.fare_amount, arrival_at=arrival_at,
            flight_number=flight_number.upper().replace(" ", ""), passenger_count=passenger_count,
            luggage_count=luggage_count, contact_phone=contact_phone, customer_notes=customer_notes,
        )
        record("airport.requested", "airport_pickup", pickup.id, actor=user)
    _notify(pickup, "We received your airport pickup request",
            "Your request is awaiting payment.", key=f"airport-requested:{pickup.id}")
    return pickup


def pickup_paid(pickup, payment):
    with transaction.atomic():
        pickup = AirportPickup.objects.select_for_update().get(pk=pickup.pk)
        if pickup.payment_status == "paid":
            return
        pickup.status = "requested"
        pickup.payment_status = "paid"
        pickup.paid_amount = int(payment.amount)
        pickup.payment_failure_reason = ""
        pickup.save()
        record("airport.paid", "airport_pickup", pickup.id, amount=str(payment.amount))
    _notify(pickup, "Your airport pickup is paid", "We have received your payment and your request.",
            key=f"pickup-receipt:{pickup.id}")


def pickup_payment_failed(pickup, payment, reason):
    with transaction.atomic():
        pickup = AirportPickup.objects.select_for_update().get(pk=pickup.pk)
        if pickup.status == "pending_payment":
            pickup.status = "payment_failed"
        pickup.payment_status = "failed"
        pickup.payment_failure_reason = reason[:500]
        pickup.save()
    _notify(pickup, "Airport pickup payment failed", f"The payment did not go through: {reason}",
            key=f"airport-payment-failed:{pickup.id}:{payment.id}")


def staff_set_status(actor, pickup, new_status):
    if pickup.payment_status != "paid":
        raise BusinessError("Only paid airport pickup requests can be managed.", code="not_paid")
    if new_status not in STAFF_TRANSITIONS.get(pickup.status, set()):
        raise BusinessError(f"A {pickup.status.replace('_', ' ')} pickup cannot become {new_status}.",
                            code="invalid_transition")
    with transaction.atomic():
        pickup = AirportPickup.objects.select_for_update().get(pk=pickup.pk)
        previous = pickup.status
        pickup.status = new_status
        pickup.save(update_fields=["status", "updated_at"])
        record("airport.status_changed", "airport_pickup", pickup.id, actor=actor, previous=previous,
               status=new_status)
    _notify(pickup, f"Your airport pickup is now {new_status.replace('_', ' ')}",
            f"Your airport pickup is now {new_status.replace('_', ' ')}.",
            key=f"airport-status:{pickup.id}:{new_status}")
    return pickup


def close_past_pickups(now=None):
    """Runs every 30 minutes. One day after arrival: accepted or in-progress pickups complete, and
    unaccepted pickups are cancelled with an admin note that says whether a refund may be due."""
    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.AIRPORT_CLOSE_AFTER_DAYS)
    completed = AirportPickup.objects.filter(status__in=["accepted", "in_progress"],
                                             arrival_at__lt=cutoff).update(status="completed")
    expired = 0
    for pickup in AirportPickup.objects.filter(status__in=["requested", "pending_payment", "payment_failed"],
                                               arrival_at__lt=cutoff):
        note = ("Expired: arrival passed before the pickup was accepted. Refund may be due."
                if pickup.payment_status == "paid"
                else "Expired: arrival passed before payment was received.")
        pickup.status = "cancelled"
        pickup.admin_notes = "\n".join(filter(None, [pickup.admin_notes, note]))
        pickup.save(update_fields=["status", "admin_notes", "updated_at"])
        record("airport.expired", "airport_pickup", pickup.id)
        expired += 1
    return completed + expired
