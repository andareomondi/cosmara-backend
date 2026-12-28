from rest_framework import serializers

from apps.bookings.models import Booking


class BookingCreateSerializer(serializers.Serializer):
    car_id = serializers.UUIDField()
    pickup_date = serializers.DateTimeField()
    return_date = serializers.DateTimeField()
    pickup_location = serializers.CharField(max_length=200)
    return_location = serializers.CharField(max_length=200)
    insurance = serializers.BooleanField(default=False)
    additional_features = serializers.ListField(child=serializers.CharField(max_length=80), required=False,
                                                default=list, max_length=20)
    notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    pay_now = serializers.BooleanField(default=True)


class BookingSerializer(serializers.ModelSerializer):
    car_name = serializers.SerializerMethodField()
    car_image = serializers.SerializerMethodField()
    car_price = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = ["id", "car", "car_name", "car_image", "pickup_date", "return_date", "pickup_location", "return_location",
                  "car_price", "total_price", "status", "insurance", "additional_features", "days", "pay_now", "notes",
                  "payment_failure_reason", "additional_fee_status", "additional_fee_amount",
                  "additional_fee_reason", "created_at"]
        read_only_fields = fields

    def get_car_name(self, obj):
        return str(obj.car) if obj.car else None

    def get_car_image(self, obj):
        return obj.car.image if obj.car and obj.car.image else None

    def get_car_price(self, obj):
        # The car's daily rental price, used for late-fee estimates on the return screen.
        return str(obj.car.price) if obj.car else None


class StaffBookingSerializer(BookingSerializer):
    customer_name = serializers.CharField(source="customer.full_name", read_only=True, default=None)
    customer_email = serializers.CharField(source="customer.email", read_only=True, default=None)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True, default=None)

    class Meta(BookingSerializer.Meta):
        fields = BookingSerializer.Meta.fields + ["customer", "customer_name", "customer_email", "customer_phone"]
        read_only_fields = fields


class AdminBookingCreateSerializer(serializers.Serializer):
    car_id = serializers.UUIDField()
    customer_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    pickup_date = serializers.DateTimeField()
    return_date = serializers.DateTimeField()
    pickup_location = serializers.CharField(max_length=200)
    return_location = serializers.CharField(max_length=200)
    total_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    insurance = serializers.BooleanField(default=False)
    additional_features = serializers.ListField(child=serializers.CharField(max_length=80), required=False,
                                                default=list)


class StatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Booking.STATUS)


class ReturnSerializer(serializers.Serializer):
    notes = serializers.CharField(max_length=5000, required=False, allow_blank=True, default="")
    damage_fee = serializers.IntegerField(min_value=0, max_value=10_000_000, default=0)


class FeeQuoteSerializer(serializers.Serializer):
    late_fee = serializers.IntegerField()
    days_late = serializers.IntegerField()
    damage_fee = serializers.IntegerField()
    total_due = serializers.IntegerField()


class RestoreSerializer(serializers.Serializer):
    previous_status = serializers.ChoiceField(choices=["pending", "confirmed"])
