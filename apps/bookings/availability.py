from django.db.models import Q

from apps.bookings.models import Booking

ACTIVE_STATUSES = ("pending", "confirmed")


def overlapping_bookings_q(start, end):
    """Q that matches cars with an active booking overlapping [start, end). Use on Car querysets."""
    return Q(
        bookings__status__in=ACTIVE_STATUSES,
        bookings__pickup_at__lt=end,
        bookings__return_at__gt=start,
    )


def overlapping_bookings(car, start, end):
    return Booking.objects.filter(
        car=car, status__in=ACTIVE_STATUSES, pickup_at__lt=end, return_at__gt=start
    )


def is_car_free(car, start, end):
    return not overlapping_bookings(car, start, end).exists()


def booked_windows(car, start, end):
    """Dates only. Never includes who booked."""
    return [
        {"from": b.pickup_at.isoformat(), "to": b.return_at.isoformat()}
        for b in overlapping_bookings(car, start, end).only("pickup_at", "return_at").order_by("pickup_at")
    ]
