import math
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.bookings.availability import is_car_free
from apps.bookings.models import Booking
from apps.cars.models import Car
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.notifications.services import notify_parties

# Transitions staff may make. Anything not listed is refused.
STAFF_TRANSITIONS = {
    "pending": {"cancelled"},
    "failed": {"cancelled"},
    "confirmed": {"completed", "cancelled"},
    "cancelled": {"confirmed"},   # restore: availability is checked again
    "completed": set(),
}


def _rental_days(pickup_at, return_at):
    seconds = (return_at - pickup_at).total_seconds()
    return max(1, math.ceil(seconds / 86400))


def create_booking(user, car_id, pickup_at, return_at, pickup_location, return_location,
                   insurance=False, additional_features=None, notes=""):
    now = timezone.now()
    if return_at <= pickup_at:
        raise BusinessError("Return date must be after pickup date.", code="invalid_dates",
                            fields={"return_at": ["Return date must be after pickup date."]})
    if pickup_at < now - timedelta(minutes=5):
        raise BusinessError("The pickup time has already passed.", code="invalid_dates",
                            fields={"pickup_at": ["Choose a future pickup time."]})

    with transaction.atomic():
        # Lock the car row so two customers can never book the same car for overlapping dates.
        car = Car.objects.select_for_update().filter(pk=car_id).first()
        if car is None or not car.available:
            raise BusinessError("This car is not available.", code="car_unavailable")
        if not is_car_free(car, pickup_at, return_at):
            raise BusinessError("This car is already booked for those dates.", code="car_booked")

        days = _rental_days(pickup_at, return_at)
        booking = Booking.objects.create(
            car=car,
            customer=user,
            pickup_at=pickup_at,
            return_at=return_at,
            pickup_location=pickup_location,
            return_location=return_location,
            days=days,
            total_price=car.price * days,
            insurance=bool(insurance),
            additional_features=list(additional_features or []),
            notes=notes,
        )
        record("booking.created", "booking", booking.id, actor=user, car=str(car.id), days=days)
    _notify_booking(booking, "New booking", "A booking was started and is waiting for payment.",
                    f"booking:{booking.id}:created")
    return booking


def booking_paid(booking, payment):
    """Called by the payments app when a payment for this booking succeeds. Idempotent."""
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        was_confirmed = booking.status == "confirmed"
        expired_but_still_valid = booking.status in ("cancelled", "failed") and booking.return_at > timezone.now()
        if booking.status == "pending" or expired_but_still_valid:
            booking.status = "confirmed"
        booking.payment_status = "paid"
        booking.paid_amount = payment.amount
        booking.payment_failure_reason = ""
        booking.save()
        if not was_confirmed and booking.customer_id:
            booking.customer.total_bookings += 1
            booking.customer.save(update_fields=["total_bookings", "updated_at"])
        record("booking.paid", "booking", booking.id, amount=str(payment.amount))
    _notify_booking(booking, "Booking confirmed", "Your booking is confirmed.", f"booking:{booking.id}:paid")


def booking_payment_failed(booking, payment, reason):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == "pending":
            booking.status = "failed"
        booking.payment_status = "failed"
        booking.payment_failure_reason = reason[:500]
        booking.save()
    _notify_booking(booking, "Payment failed", f"The payment for your booking did not go through: {reason}",
                    f"booking:{booking.id}:payment_failed:{payment.id}")


def cancel_booking(user, booking):
    if booking.customer_id != user.id:
        raise BusinessError("Booking not found.", code="not_found")
    if booking.status not in ("pending", "confirmed") or booking.pickup_at <= timezone.now():
        raise BusinessError("This booking can no longer be cancelled online. Please contact us.",
                            code="not_cancellable")
    return _set_status(booking, "cancelled", actor=user, message="Your booking has been cancelled.")


def staff_set_status(actor, booking, new_status):
    allowed = STAFF_TRANSITIONS.get(booking.status, set())
    if new_status not in allowed:
        raise BusinessError(f"A {booking.status} booking cannot become {new_status}.", code="invalid_transition")
    if booking.status == "cancelled" and new_status == "confirmed":
        if not is_car_free(booking.car, booking.pickup_at, booking.return_at):
            raise BusinessError("The car has been booked for these dates since this booking was cancelled.",
                                code="car_booked")
    return _set_status(booking, new_status, actor=actor, message=f"Your booking is now {new_status}.")


def _set_status(booking, new_status, actor, message):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        previous = booking.status
        booking.status = new_status
        booking.save(update_fields=["status", "updated_at"])
        record("booking.status_changed", "booking", booking.id, actor=actor, previous=previous, status=new_status)
    _notify_booking(booking, f"Booking {new_status}", message, f"booking:{booking.id}:status:{new_status}:{timezone.now().timestamp()}")
    return booking


def expire_unpaid_bookings(now=None):
    """Bookings still unpaid after the payment window are marked failed. Run every 5 minutes."""
    now = now or timezone.now()
    cutoff = now - timedelta(minutes=settings.PAYMENT_WINDOW_MINUTES)
    stale = Booking.objects.filter(
        status="pending", payment_status__in=["pending", "failed"], created_at__lt=cutoff
    )
    count = 0
    with transaction.atomic():
        for booking in stale.select_for_update():
            booking.status = "failed"
            booking.payment_failure_reason = "Payment was never received."
            booking.save(update_fields=["status", "payment_failure_reason", "updated_at"])
            record("booking.expired", "booking", booking.id)
            count += 1
    return count


def _notify_booking(booking, subject, message, key):
    car = booking.car
    customer = booking.customer
    partner = car.partner
    facts = [
        ("Booking", str(booking.id)[:8].upper()),
        ("Car", str(car)),
        ("Pickup", f"{booking.pickup_at:%d %b %Y %H:%M} at {booking.pickup_location}"),
        ("Return", f"{booking.return_at:%d %b %Y %H:%M} at {booking.return_location}"),
        ("Days", booking.days),
        ("Total", f"KES {booking.total_price:,.0f}"),
        ("Status", booking.status),
    ]
    partner_facts = None
    if partner:
        partner_facts = [
            ("Payout per day", f"KES {car.partner_payout_per_day:,.0f}" if car.partner_payout_per_day else None),
            ("Expected payout", f"KES {(car.partner_payout_per_day or 0) * booking.days:,.0f}"),
        ]
    notify_parties(
        key=key,
        event=subject,
        subject=subject,
        message=message,
        facts=facts,
        customer={"name": customer.full_name if customer else "", "email": customer.email if customer else "",
                  "phone": customer.phone if customer else ""} if customer else None,
        partner={"name": partner.full_name, "email": partner.email} if partner else None,
        partner_facts=partner_facts,
    )
