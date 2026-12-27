from rest_framework import generics

from apps.cars.models import Car
from apps.cars.serializers import StaffCarSerializer
from apps.core.permissions import IsSuperAdmin


class StaffCarListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffCarSerializer
    queryset = Car.objects.all()


class StaffCarDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffCarSerializer
    queryset = Car.objects.all()

    def perform_destroy(self, instance):
        from apps.bookings.models import Booking
        from apps.core.exceptions import BusinessError

        if Booking.objects.filter(car=instance, status__in=["pending", "confirmed"]).exists():
            raise BusinessError("This car has active bookings. Cancel or complete them first.", code="car_in_use")
        instance.delete()
