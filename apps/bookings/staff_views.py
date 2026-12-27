from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings import services
from apps.bookings.models import Booking
from apps.bookings.serializers import StaffBookingSerializer
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsStaff


class StaffBookingListView(generics.ListAPIView):
    permission_classes = [IsStaff]
    serializer_class = StaffBookingSerializer

    def get_queryset(self):
        qs = Booking.objects.select_related("car", "customer").order_by("-created_at")
        status = self.request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        return qs


class StaffBookingStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[c[0] for c in Booking.STATUS])


class StaffBookingStatusView(APIView):
    permission_classes = [IsStaff]

    def patch(self, request, pk):
        booking = Booking.objects.select_related("car", "customer").filter(pk=pk).first()
        if booking is None:
            raise BusinessError("Booking not found.", code="not_found")
        serializer = StaffBookingStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = services.staff_set_status(request.user, booking, serializer.validated_data["status"])
        return Response(StaffBookingSerializer(booking).data)
