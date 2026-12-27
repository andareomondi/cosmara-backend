from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.airport import services
from apps.airport.models import AirportPickup, AirportPickupRate
from apps.airport.serializers import (
    PickupCreateSerializer,
    PickupSerializer,
    PickupStatusSerializer,
    RateSerializer,
    StaffPickupSerializer,
)
from apps.core.permissions import IsStaff, IsSuperAdmin
from apps.payments import services as payments
from apps.payments.views import PaymentStateSerializer


class RateListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = RateSerializer
    pagination_class = None

    def get_queryset(self):
        return AirportPickupRate.objects.filter(is_active=True)


class MyPickupsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = PickupSerializer

    def get_queryset(self):
        return AirportPickup.objects.filter(customer=self.request.user).select_related("rate")


class PickupCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=PickupCreateSerializer, responses=PickupSerializer)
    def post(self, request):
        s = PickupCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        pickup = services.create_pickup(request.user, **s.validated_data)
        return Response(PickupSerializer(pickup).data, status=201)


class PickupPayView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None)
    @extend_schema(request=None, responses=PaymentStateSerializer)
    def post(self, request, pk):
        get_object_or_404(AirportPickup, pk=pk, customer=request.user)
        return Response(payments.initiate(request.user, "airport", pk, phone=request.data.get("phone")))


class StaffPickupListView(generics.ListAPIView):
    permission_classes = [IsStaff]
    serializer_class = StaffPickupSerializer
    queryset = AirportPickup.objects.select_related("customer", "rate")


class StaffPickupStatusView(APIView):
    permission_classes = [IsStaff]

    @extend_schema(request=PickupStatusSerializer, responses=StaffPickupSerializer)
    def patch(self, request, pk):
        s = PickupStatusSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        pickup = get_object_or_404(AirportPickup, pk=pk)
        pickup = services.staff_set_status(request.user, pickup, s.validated_data["status"])
        return Response(StaffPickupSerializer(pickup).data)


class StaffRateListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = RateSerializer
    queryset = AirportPickupRate.objects.all()
    pagination_class = None


class StaffRateDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = RateSerializer
    queryset = AirportPickupRate.objects.all()
