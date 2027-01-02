from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cars import selectors
from apps.cars.models import Car
from apps.cars.serializers import (
    AvailabilitySerializer,
    AvailabilityToggleSerializer,
    CarAvailabilityQuerySerializer,
    PublicCarSerializer,
    StaffCarSerializer,
)
from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsSuperAdmin
from apps.notifications.services import notify_parties


class CarListView(generics.ListAPIView):
    """Browse rentable cars. Filters: type, transmission, fuel, seats_min, chauffeured, q."""

    permission_classes = [AllowAny]
    serializer_class = PublicCarSerializer
    pagination_class = None

    @extend_schema(parameters=[
        OpenApiParameter("type", str), OpenApiParameter("transmission", str), OpenApiParameter("fuel", str),
        OpenApiParameter("seats_min", int), OpenApiParameter("chauffeured", bool), OpenApiParameter("q", str),
    ])
    def get_queryset(self):
        return selectors.public_cars(self.request.query_params)


class CarDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicCarSerializer
    queryset = Car.objects.all()


class CarAvailabilityView(APIView):
    """Which cars are already booked for a window. Returns car ids only, never renter details."""

    permission_classes = [AllowAny]

    @extend_schema(parameters=[OpenApiParameter("pickup", str, required=True),
                               OpenApiParameter("return", str, required=True)],
                   responses=AvailabilitySerializer)
    def get(self, request):
        s = CarAvailabilityQuerySerializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        if s.validated_data["return"] <= s.validated_data["pickup"]:
            raise ValidationError({"return": ["Return must be after pickup."]})
        ids = selectors.unavailable_car_ids(s.validated_data["pickup"], s.validated_data["return"])
        return Response({"unavailable_car_ids": ids})


class StaffCarListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffCarSerializer
    pagination_class = None
    queryset = Car.objects.select_related("partner").all()


class StaffCarDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffCarSerializer
    queryset = Car.objects.select_related("partner").all()

    def perform_destroy(self, instance):
        from apps.bookings.models import Booking

        if Booking.objects.filter(car=instance, status__in=["pending", "confirmed"]).exists():
            raise BusinessError("This car has active bookings. Cancel or complete them first.", code="car_booked")
        partner = instance.partner
        label = str(instance)
        car_id = instance.pk
        instance.delete()
        record("car.deleted", "car", car_id, actor=self.request.user, name=label)
        if partner:
            notify_parties(
                key=f"car-removed:{label}:{partner.id}", event="Car removed from listings",
                subject="Your car has been removed from our listings",
                message=f"{label} has been removed from our listings.", facts=[("Car", label)],
                customer=None, partner={"name": partner.full_name, "email": partner.email,
                                        "phone": partner.phone},
            )


class StaffCarAvailabilityView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=AvailabilityToggleSerializer, responses=PublicCarSerializer)
    def patch(self, request, pk):
        car = get_object_or_404(Car, pk=pk)
        s = AvailabilityToggleSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        car.available = s.validated_data["available"]
        car.save(update_fields=["available", "updated_at"])
        record("car.availability_changed", "car", car.pk, actor=request.user, available=car.available)
        if car.partner:
            state = "available" if car.available else "unavailable"
            notify_parties(
                key=f"car-availability:{car.id}:{state}:{car.updated_at.timestamp()}",
                event="Car availability changed",
                subject=f"Your car is now {state} for hire",
                message=f"{car} is now {state} for hire.",
                facts=[("Car", str(car)), ("Available", "Yes" if car.available else "No")],
                customer=None,
                partner={"name": car.partner.full_name, "email": car.partner.email, "phone": car.partner.phone},
            )
        return Response(PublicCarSerializer(car).data)
