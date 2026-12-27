from rest_framework import serializers

from apps.cars.models import Car

PUBLIC_FIELDS = [
    "id", "name", "model", "year", "price", "rating", "reviews_count", "image", "images", "type",
    "seats", "transmission", "fuel", "fuel_consumption", "features", "description", "available",
    "chauffeured",
]


class PublicCarSerializer(serializers.ModelSerializer):
    """What anyone can see. Partner and payout fields are deliberately absent."""

    class Meta:
        model = Car
        fields = PUBLIC_FIELDS


class StaffCarSerializer(serializers.ModelSerializer):
    """Super admins can also see and set who owns the car and the partner payout."""

    class Meta:
        model = Car
        fields = PUBLIC_FIELDS + ["partner", "partner_payout_per_day"]
        read_only_fields = ["rating", "reviews_count"]
