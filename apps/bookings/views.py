from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.bookings import services
from apps.bookings.models import Booking
from apps.bookings.serializers import (
    AdminBookingCreateSerializer,
    BookingCreateSerializer,
    BookingSerializer,
    FeeQuoteSerializer,
    RestoreSerializer,
    ReturnSerializer,
    StaffBookingSerializer,
    StatusSerializer,
)
from apps.core.permissions import IsStaff, IsSuperAdmin
from apps.payments import services as payments
from apps.payments.views import PaymentStateSerializer


class MyBookingsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return Booking.objects.filter(customer=self.request.user).select_related("car")


class BookingCreateView(APIView):
    """Create a booking. Price is calculated on the server from the car's daily rate."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=BookingCreateSerializer, responses=BookingSerializer)
    def post(self, request):
        s = BookingCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        booking = services.create_booking(request.user, **s.validated_data)
        return Response(BookingSerializer(booking).data, status=201)


class BookingDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return Booking.objects.filter(customer=self.request.user).select_related("car")


class BookingCancelView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=BookingSerializer)
    def post(self, request, pk):
        booking = get_object_or_404(Booking, pk=pk)
        return Response(BookingSerializer(services.customer_cancel(request.user, booking)).data)


class BookingRestoreView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=RestoreSerializer, responses=BookingSerializer)
    def post(self, request, pk):
        s = RestoreSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        booking = get_object_or_404(Booking, pk=pk)
        booking = services.customer_restore(request.user, booking, s.validated_data["previous_status"])
        return Response(BookingSerializer(booking).data)


class BookingPayView(APIView):
    """Start a Paystack checkout for a pending or failed booking."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None)
    @extend_schema(request=None, responses=PaymentStateSerializer)
    def post(self, request, pk):
        booking = get_object_or_404(Booking, pk=pk)
        return Response(payments.initiate(request.user, "booking", booking.pk, phone=request.data.get("phone")))


class StaffBookingListView(generics.ListAPIView):
    permission_classes = [IsStaff]
    serializer_class = StaffBookingSerializer

    def get_queryset(self):
        qs = Booking.objects.select_related("car", "customer", "car__partner")
        if status := self.request.query_params.get("status"):
            qs = qs.filter(status=status)
        return qs


class StaffBookingDetailView(generics.RetrieveAPIView):
    permission_classes = [IsStaff]
    serializer_class = StaffBookingSerializer
    queryset = Booking.objects.select_related("car", "customer", "car__partner")


class StaffBookingStatusView(APIView):
    permission_classes = [IsStaff]

    @extend_schema(request=StatusSerializer, responses=StaffBookingSerializer)
    def patch(self, request, pk):
        s = StatusSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        booking = get_object_or_404(Booking, pk=pk)
        booking = services.staff_set_status(request.user, booking, s.validated_data["status"])
        return Response(StaffBookingSerializer(booking).data)


class StaffAdminBookingCreateView(APIView):
    """Walk-in or phone booking created by staff. Confirmed immediately, no payment step."""

    permission_classes = [IsSuperAdmin]

    @extend_schema(request=AdminBookingCreateSerializer, responses=StaffBookingSerializer)
    def post(self, request):
        from apps.cars.models import Car

        s = AdminBookingCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        car = get_object_or_404(Car, pk=d.pop("car_id"))
        customer = User.objects.filter(pk=d.pop("customer_id")).first() if d.get("customer_id") else None
        d.pop("customer_id", None)
        booking = services.admin_create_booking(request.user, car, customer, **d)
        return Response(StaffBookingSerializer(booking).data, status=201)


class StaffReturnFeeQuoteView(APIView):
    permission_classes = [IsStaff]

    @extend_schema(responses=FeeQuoteSerializer)
    def get(self, request, pk):
        booking = get_object_or_404(Booking.objects.select_related("car"), pk=pk)
        late, days_late = services.fee_for_return(booking)
        return Response({"late_fee": late, "days_late": days_late, "damage_fee": 0, "total_due": late})


class StaffProcessReturnView(APIView):
    """Complete a return with no outstanding fee."""

    permission_classes = [IsStaff]

    @extend_schema(request=ReturnSerializer, responses=StaffBookingSerializer)
    def post(self, request, pk):
        s = ReturnSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        booking = get_object_or_404(Booking.objects.select_related("car", "customer", "car__partner"), pk=pk)
        booking = services.process_return(request.user, booking, s.validated_data["notes"],
                                          s.validated_data["damage_fee"])
        return Response(StaffBookingSerializer(booking).data)


class StaffChargeReturnFeeView(APIView):
    """Start a Paystack checkout for a late or damage fee. The return completes when it is paid."""

    permission_classes = [IsStaff]

    @extend_schema(request=ReturnSerializer)
    @extend_schema(request=ReturnSerializer, responses=PaymentStateSerializer)
    def post(self, request, pk):
        s = ReturnSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        booking = get_object_or_404(Booking.objects.select_related("car"), pk=pk)
        services.prepare_fee_charge(request.user, booking, s.validated_data["notes"],
                                    s.validated_data["damage_fee"])
        return Response(payments.initiate(request.user, "facilitator", booking.pk))
