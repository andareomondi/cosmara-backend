from rest_framework import serializers

from apps.airport.models import AirportPickup, AirportPickupRate


class RateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AirportPickupRate
        fields = ["id", "airport_code", "airport_name", "destination", "fare_amount", "currency", "is_active",
                  "created_at", "updated_at"]
        read_only_fields = ["id", "currency", "created_at", "updated_at"]

    def validate_airport_code(self, value):
        import re

        value = value.upper()
        if not re.fullmatch(r"[A-Z0-9-]{2,12}", value):
            raise serializers.ValidationError("Use 2 to 12 letters, digits or hyphens.")
        return value


class PickupSerializer(serializers.ModelSerializer):
    class Meta:
        model = AirportPickup
        fields = ["id", "rate", "airport_code", "airport_name", "destination", "fare_amount", "currency", "arrival_at",
                  "flight_number", "passenger_count", "luggage_count", "contact_phone", "customer_notes",
                  "status", "payment_status", "payment_failure_reason", "paid_amount", "created_at", "updated_at"]
        read_only_fields = ["id", "rate", "airport_code", "airport_name", "destination", "fare_amount", "currency",
                            "status", "payment_status", "payment_failure_reason", "paid_amount", "created_at",
                            "updated_at"]


class StaffPickupSerializer(PickupSerializer):
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    customer_email = serializers.CharField(source="customer.email", read_only=True)

    class Meta(PickupSerializer.Meta):
        fields = PickupSerializer.Meta.fields + ["customer", "customer_name", "customer_email", "admin_notes"]
        read_only_fields = PickupSerializer.Meta.fields + ["customer"]


class PickupCreateSerializer(serializers.Serializer):
    rate_id = serializers.UUIDField()
    arrival_at = serializers.DateTimeField()
    passenger_count = serializers.IntegerField(min_value=1, max_value=30)
    luggage_count = serializers.IntegerField(min_value=0, max_value=50, default=0)
    flight_number = serializers.RegexField(r"^[A-Za-z0-9\- ]{2,20}$", required=False, allow_blank=True, default="")
    contact_phone = serializers.CharField(min_length=9, max_length=20)
    customer_notes = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class PickupStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["accepted", "in_progress", "completed", "rejected", "cancelled"])
