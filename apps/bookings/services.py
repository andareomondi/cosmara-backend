from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.bookings.availability import is_car_free
from apps.bookings.models import Booking
from apps.cars.models import Car
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.core.money import late_return_fee, rental_days
from apps.notifications.services import notify_parties

# Allowed admin/staff transitions. Terminal: completed, cancelled, failed.
ALLOWED_TRANSITIONS = {
    "pending": {"confirmed", "cancelled", "failed"},
    "confirmed": {"completed", "cancelled", "failed"},
}
CANCELLABLE = {"pending", "confirmed"}


def _recipients(booking):
    customer = booking.customer
    car = booking.car
    partner = car.partner if car and car.partner_id else None
    return (
        {"name": customer.full_name, "email": customer.email, "phone": customer.phone} if customer else None,
        {"name": partner.full_name, "email": partner.email, "phone": partner.phone} if partner else None,
    )


def _facts(booking):
    car = booking.car
    return [
        ("Reference", str(booking.id)[:8].upper()),
        ("Car", str(car) if car else "Removed car"),
        ("Pickup", f"{booking.pickup_date:%d %b %Y %H:%M} at {booking.pickup_location}"),
        ("Return", f"{booking.return_date:%d %b %Y %H:%M} at {booking.return_location}"),
        ("Days", booking.days),
        ("Total", f"KES {booking.total_price:,.0f}"),
    ]


def notify_change(booking, key, event, subject, message):
    customer, partner = _recipients(booking)
    partner_facts = None
    if partner and booking.car:
        payout = (booking.car.partner_payout_per_day or 0) * booking.days
        partner_facts = [("Payout", f"KES {payout:,.0f}"), ("Renter details", "Not shared with partners")]
    notify_parties(key=key, event=event, subject=subject, message=message, facts=_facts(booking),
                   customer=customer, partner=partner, partner_facts=partner_facts)


def create_booking(customer, car_id, pickup, return_, pickup_location, return_location,
                   insurance=False, additional_features=None, notes="", pay_now=True):
    if return_ <= pickup:
        raise BusinessError("Return must be after pickup.", code="invalid_window",
                            fields={"return_date": ["Return must be after pickup."]})
    if pickup < timezone.now():
        raise BusinessError("Pickup must be in the future.", code="invalid_window",
                            fields={"pickup_date": ["Pickup must be in the future."]})
    try:
        with transaction.atomic():
            car = Car.objects.select_for_update().filter(pk=car_id, available=True).first()
            if car is None:
                raise BusinessError("That car is not available for hire.", code="car_unavailable")
            if not is_car_free(car.pk, pickup, return_):
                raise BusinessError("That car is already booked for these dates.", code="car_booked")
            days = rental_days(pickup, return_)
            booking = Booking.objects.create(
                car=car, customer=customer, pickup_date=pickup, return_date=return_,
                pickup_location=pickup_location, return_location=return_location,
                total_price=car.price * days, days=days, insurance=insurance,
                additional_features=additional_features or [], notes=notes, pay_now=pay_now,
            )
            record("booking.created", "booking", booking.id, actor=customer)
    except IntegrityError:
        raise BusinessError("That car is already booked for these dates.", code="car_booked")
    notify_change(booking, key=f"booking-created:{booking.id}", event="Booking received",
                  subject="We have received your booking",
                  message="We will confirm your booking shortly.")
    return booking


def booking_paid(booking, payment):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == "confirmed":
            return  # already confirmed by an earlier webhook or callback
        booking.status = "confirmed"  # the payment path can confirm from pending or failed
        booking.payment_failure_reason = ""
        booking.save(update_fields=["status", "payment_failure_reason", "updated_at"])
        if booking.customer_id:
            booking.customer.total_bookings += 1
            booking.customer.save(update_fields=["total_bookings"])
        record("booking.paid", "booking", booking.id, amount=str(payment.amount))
    notify_change(booking, key=f"booking-receipt:{booking.id}", event="Booking confirmed",
                  subject="Your booking is confirmed", message="Your payment was received.")


def booking_payment_failed(booking, payment, reason):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        if booking.status == "confirmed":
            return
        booking.status = "failed"
        booking.payment_failure_reason = reason[:500]
        booking.save(update_fields=["status", "payment_failure_reason", "updated_at"])
    key_suffix = payment.id if payment else "expired"
    notify_change(booking, key=f"booking-payment-failed:{booking.id}:{key_suffix}", event="Payment failed",
                  subject="Your payment did not go through", message=f"The payment did not go through: {reason}")


def customer_cancel(user, booking):
    if booking.customer_id != user.id and user.role not in ("facilitator", "super_admin"):
        raise BusinessError("Booking not found.", code="not_found")
    if booking.status not in CANCELLABLE:
        raise BusinessError("This booking can no longer be cancelled.", code="not_cancellable")
    return _set_status(booking, "cancelled", actor=user, key=f"booking-cancelled:{booking.id}",
                       subject="Your booking has been cancelled", message="Your booking has been cancelled.")


def customer_restore(user, booking, previous_status):
    if booking.customer_id != user.id and user.role not in ("facilitator", "super_admin"):
        raise BusinessError("Booking not found.", code="not_found")
    if previous_status not in CANCELLABLE:
        raise BusinessError("The previous booking status is not restorable.", code="invalid")
    if booking.status != "cancelled":
        raise BusinessError("This booking is no longer cancelled.", code="invalid_transition")
    if not is_car_free(booking.car_id, booking.pickup_date, booking.return_date, exclude_id=booking.pk):
        raise BusinessError("The car has been booked for these dates since cancellation.", code="car_booked")
    return _set_status(booking, previous_status, actor=user, key=f"booking-restored:{booking.id}",
                       subject="Your booking has been restored", message="Your cancelled booking has been restored.")


def staff_set_status(actor, booking, new_status):
    allowed = ALLOWED_TRANSITIONS.get(booking.status, set())
    if new_status not in allowed:
        raise BusinessError(f"A {booking.status} booking cannot become {new_status}.", code="invalid_transition")
    return _set_status(booking, new_status, actor=actor, key=f"booking-status:{booking.id}:{new_status}",
                       subject=f"Booking {new_status}", message=f"Your booking is now {new_status}.")


def _set_status(booking, new_status, actor, key, subject, message):
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        previous = booking.status
        booking.status = new_status
        booking.save(update_fields=["status", "updated_at"])
        record("booking.status_changed", "booking", booking.id, actor=actor, previous=previous, status=new_status)
    notify_change(booking, key=key, event=f"Booking {new_status}", subject=subject, message=message)
    return booking


def admin_create_booking(actor, car, customer, pickup, return_, pickup_location, return_location,
                         total_price, insurance=False, additional_features=None):
    if return_ <= pickup:
        raise BusinessError("The return date must be after the pickup date.", code="invalid_window")
    try:
        with transaction.atomic():
            car = Car.objects.select_for_update().get(pk=car.pk)
            if not is_car_free(car.pk, pickup, return_):
                raise BusinessError("That car is already booked for these dates.", code="car_booked")
            booking = Booking.objects.create(
                car=car, customer=customer, pickup_date=pickup, return_date=return_,
                pickup_location=pickup_location, return_location=return_location, total_price=total_price,
                status="pending", days=rental_days(pickup, return_), insurance=insurance,
                additional_features=additional_features or [], pay_now=True,
            )
            record("booking.admin_created", "booking", booking.id, actor=actor)
    except IntegrityError:
        raise BusinessError("That car is already booked for these dates.", code="car_booked")
    # Stays pending until the Paystack payment clears; the payment path then confirms it.
    notify_change(booking, key=f"admin-booking:{booking.id}", event="Booking received",
                  subject="We have received your booking",
                  message="Complete your payment to confirm your booking.")
    return booking


def fee_for_return(booking):
    """Return (late_fee, days_late) for a confirmed booking, using the car's daily price."""
    daily = booking.car.price if booking.car else 0
    days_late, fee = late_return_fee(booking.return_date, daily)
    return fee, days_late


def process_return(actor, booking, notes, damage_fee):
    if booking.status != "confirmed":
        raise BusinessError("This booking is not eligible for return processing.", code="invalid_transition")
    late, _ = fee_for_return(booking)
    if late + damage_fee > 0:
        raise BusinessError(f"KES {late + damage_fee} is due. Collect it before completing the return.",
                            code="fee_due")
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        if booking.status != "confirmed":
            raise BusinessError("This return has already been processed.", code="invalid_transition")
        booking.status = "completed"
        booking.notes = notes
        booking.save(update_fields=["status", "notes", "updated_at"])
        if booking.car_id:
            Car.objects.filter(pk=booking.car_id).update(available=True)
        record("booking.returned", "booking", booking.id, actor=actor, damage_fee=damage_fee)
    notify_change(booking, key=f"booking-returned:{booking.id}", event="Car returned",
                  subject="Your car return is complete",
                  message="Thank you for returning your car. Your booking is now complete.")
    return booking


def prepare_fee_charge(actor, booking, notes, damage_fee):
    """Save the inspection notes and work out the additional fee before a facilitator charges it."""
    if booking.status != "confirmed":
        raise BusinessError("This booking is not eligible for return processing.", code="invalid_transition")
    if booking.additional_fee_status == "confirmed":
        raise BusinessError("The fee for this return has already been paid.", code="already_paid")
    late, _ = fee_for_return(booking)
    total = late + damage_fee
    if total <= 0:
        raise BusinessError("No fee is due. Complete the return instead.", code="no_fee")
    booking.notes = notes
    booking.additional_fee_amount = total
    booking.additional_fee_reason = f"Late fee KES {late}, damage fee KES {damage_fee}"
    booking.additional_fee_status = "pending"
    booking.save(update_fields=["notes", "additional_fee_amount", "additional_fee_reason",
                                "additional_fee_status", "updated_at"])
    return total


def fee_paid(booking, payment):
    """The facilitator's fee is paid: complete the return and free the car, as processCarReturn does."""
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        if booking.additional_fee_status == "confirmed":
            return
        booking.additional_fee_status = "confirmed"
        booking.status = "completed"
        booking.save(update_fields=["additional_fee_status", "status", "updated_at"])
        if booking.car_id:
            Car.objects.filter(pk=booking.car_id).update(available=True)
        record("booking.fee_paid", "booking", booking.id, amount=str(payment.amount))
    notify_change(booking, key=f"booking-returned:{booking.id}", event="Car returned",
                  subject="Your car return is complete",
                  message="Your additional fee was received and your booking is now complete.")


def fee_failed(booking, payment, reason):
    Booking.objects.filter(pk=booking.pk).update(additional_fee_status="failed")


def expire_unpaid_bookings(now=None):
    """Pay-now bookings with no successful payment after the window move to failed. Runs every 5 minutes."""
    from datetime import timedelta

    from django.conf import settings

    now = now or timezone.now()
    cutoff = now - timedelta(minutes=settings.PAYMENT_WINDOW_MINUTES)
    stale = Booking.objects.filter(status="pending", pay_now=True, created_at__lt=cutoff)
    count = 0
    from apps.payments.models import Payment

    for booking in stale:
        if Payment.objects.paid_for(booking):
            continue
        booking_payment_failed(booking, None, "Payment was never received.")
        count += 1
    return count
