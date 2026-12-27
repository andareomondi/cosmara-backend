from django.utils.dateparse import parse_datetime
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.availability import booked_windows
from apps.cars.models import Car
from apps.cars.selectors import available_cars
from apps.cars.serializers import PublicCarSerializer
from apps.core.exceptions import BusinessError


class CarListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicCarSerializer

    def get_queryset(self):
        return available_cars(self.request.query_params)


class CarDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicCarSerializer
    queryset = Car.objects.all()


class CarAvailabilityView(APIView):
    """Booked windows for the calendar. Returns only dates, never who booked."""

    permission_classes = [AllowAny]

    def get(self, request, pk):
        car = Car.objects.filter(pk=pk).first()
        if car is None:
            raise BusinessError("Car not found.", code="not_found")
        start = parse_datetime(request.query_params.get("from", ""))
        end = parse_datetime(request.query_params.get("to", ""))
        if start is None or end is None or end <= start:
            raise BusinessError("Give a valid from and to date-time.", code="invalid_range")
        windows = booked_windows(car, start, end)
        return Response({"car": str(car.id), "available": car.available, "booked": windows},
                        status=status.HTTP_200_OK)
