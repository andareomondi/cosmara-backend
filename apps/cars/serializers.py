from rest_framework import serializers

from apps.cars.models import Car

PUBLIC_FIELDS = ["id", "name", "model", "year", "price", "rating", "reviews", "image", "images", "type", "seats",
                 "transmission", "fuel", "fuel_consumption", "features", "description", "available", "chauffeured"]


class PublicCarSerializer(serializers.ModelSerializer):
    class Meta:
        model = Car
        fields = PUBLIC_FIELDS


class StaffCarSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source="partner.full_name", read_only=True, default=None)

    class Meta:
        model = Car
        fields = PUBLIC_FIELDS + ["partner", "partner_name", "partner_payout_per_day", "created_at", "updated_at"]
        read_only_fields = ["id", "rating", "reviews", "created_at", "updated_at"]


class CarAvailabilityQuerySerializer(serializers.Serializer):
    pickup = serializers.DateTimeField()
    return_ = serializers.DateTimeField(source="return")


class AvailabilitySerializer(serializers.Serializer):
    unavailable_car_ids = serializers.ListField(child=serializers.UUIDField())


class AvailabilityToggleSerializer(serializers.Serializer):
    available = serializers.BooleanField()
