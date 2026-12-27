from django.db.models import Q

from apps.bookings.availability import overlapping_bookings_q
from apps.cars.models import Car


def public_cars(params):
    qs = Car.objects.filter(available=True)
    if t := params.get("type"):
        qs = qs.filter(type=t)
    if tr := params.get("transmission"):
        qs = qs.filter(transmission=tr)
    if f := params.get("fuel"):
        qs = qs.filter(fuel=f)
    if seats := params.get("seats_min"):
        qs = qs.filter(seats__gte=int(seats))
    if chauffeured := params.get("chauffeured"):
        qs = qs.filter(chauffeured=chauffeured.lower() in ("1", "true", "yes"))
    if q := params.get("q"):
        qs = qs.filter(Q(name__icontains=q) | Q(model__icontains=q))
    return qs


def unavailable_car_ids(pickup, return_):
    """Cars with an active booking that overlaps the given window."""
    from apps.bookings.models import Booking

    return list(
        Booking.objects.filter(overlapping_bookings_q(pickup, return_))
        .values_list("car_id", flat=True).distinct()
    )
