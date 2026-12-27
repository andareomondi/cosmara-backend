from rest_framework import serializers

from apps.bookings.models import Booking
from apps.cars.serializers import PublicCarSerializer


class BookingCreateSerializer(serializers.Serializer):
    car_id = serializers.UUIDField()
    pickup_at = serializers.DateTimeField()
    return_at = serializers.DateTimeField()
    pickup_location = serializers.CharField(max_length=200)
    return_location = serializers.CharField(max_length=200)
    insurance = serializers.BooleanField(required=False, default=False)
    additional_features = serializers.ListField(child=serializers.CharField(max_length=80), required=False, default=list, max_length=20)
    notes = serializers.CharField(max_length=1500, required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20)


class PayBookingSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)


class BookingSerializer(serializers.ModelSerializer):
    """What the customer sees about their own booking."""

    car = PublicCarSerializer(read_only=True)

    class Meta:
        model = Booking
        fields = ["id", "car", "pickup_at", "return_at", "pickup_location", "return_location", "days",
                  "total_price", "insurance", "additional_features", "status", "payment_status",
                  "payment_failure_reason", "created_at"]


class StaffBookingSerializer(BookingSerializer):
    """Staff see the renter's details. Partners never use this serializer."""

    customer = serializers.SerializerMethodField()

    class Meta(BookingSerializer.Meta):
        fields = BookingSerializer.Meta.fields + ["customer", "notes", "paid_amount"]

    def get_customer(self, booking):
        user = booking.customer
        if user is None:
            return None
        return {"id": str(user.id), "name": user.full_name, "email": user.email, "phone": user.phone}
