
from apps.bookings.availability import overlapping_bookings_q
from apps.cars.models import Car


def available_cars(params):
    """Cars that are switched on and, if dates are given, free for the whole window."""
    qs = Car.objects.filter(available=True)
    if params.get("type"):
        qs = qs.filter(type__iexact=params["type"])
    if params.get("transmission"):
        qs = qs.filter(transmission=params["transmission"])
    if params.get("fuel"):
        qs = qs.filter(fuel=params["fuel"])
    if params.get("seats_min"):
        qs = qs.filter(seats__gte=int(params["seats_min"]))
    if params.get("pickup") and params.get("return"):
        from django.utils.dateparse import parse_datetime

        start = parse_datetime(params["pickup"])
        end = parse_datetime(params["return"])
        if start and end and end > start:
            busy = Car.objects.filter(overlapping_bookings_q(start, end)).values("id")
            qs = qs.exclude(id__in=busy)
    return qs.order_by("price")
