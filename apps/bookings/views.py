from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings import services
from apps.bookings.models import Booking
from apps.bookings.serializers import (
    BookingCreateSerializer,
    BookingSerializer,
    PayBookingSerializer,
)
from apps.core.exceptions import BusinessError
from apps.payments import services as payments
from apps.payments.phone import normalize_ke_phone


class MyBookingsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return Booking.objects.filter(customer=self.request.user).select_related("car")


class BookingCreateView(APIView):
    """Create a booking and start the M-Pesa payment.

    If the payment cannot be started the booking still exists (status failed), and the response says
    why, so the customer can retry from the same booking.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "public_write"

    def post(self, request):
        serializer = BookingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        phone = data.pop("phone")
        try:
            normalize_ke_phone(phone)
        except ValueError as exc:
            raise BusinessError(str(exc), code="invalid_phone", fields={"phone": [str(exc)]})

        booking = services.create_booking(request.user, **data)
        payment_error = None
        try:
            payments.start_payment(booking, "booking", booking.total_price, phone,
                                   description=f"Car hire {booking.car.name}"[:13])
        except BusinessError as exc:
            payment_error = exc.detail
        booking.refresh_from_db()
        body = BookingSerializer(booking).data
        body["payment_error"] = payment_error
        return Response(body, status=status.HTTP_201_CREATED)


class BookingPayView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "public_write"

    def post(self, request, pk):
        booking = Booking.objects.filter(pk=pk, customer=request.user).first()
        if booking is None:
            raise BusinessError("Booking not found.", code="not_found")
        if booking.status not in ("pending", "failed"):
            raise BusinessError("This booking does not need payment.", code="not_payable")
        if booking.return_at <= timezone.now():
            raise BusinessError("This booking has already ended.", code="not_payable")
        serializer = PayBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if booking.status == "failed":
            booking.status = "pending"
            booking.save(update_fields=["status", "updated_at"])
        payments.retry_push(booking, "booking", serializer.validated_data["phone"])
        booking.refresh_from_db()
        return Response(BookingSerializer(booking).data)


class BookingCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        booking = Booking.objects.filter(pk=pk).select_related("car", "customer").first()
        if booking is None:
            raise BusinessError("Booking not found.", code="not_found")
        booking = services.cancel_booking(request.user, booking)
        return Response(BookingSerializer(booking).data)
