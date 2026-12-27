from django.db.models import Q

ACTIVE_STATUSES = ["pending", "confirmed"]


def overlapping_bookings_q(pickup, return_):
    """A booking overlaps when it starts before the window ends and ends after the window starts."""
    return Q(status__in=ACTIVE_STATUSES, pickup_date__lt=return_, return_date__gt=pickup)


def is_car_free(car_id, pickup, return_, exclude_id=None):
    from apps.bookings.models import Booking

    qs = Booking.objects.filter(car_id=car_id).filter(overlapping_bookings_q(pickup, return_))
    if exclude_id:
        qs = qs.exclude(pk=exclude_id)
    return not qs.exists()
