from rest_framework import serializers

from apps.reviews.models import Review


class ReviewCreateSerializer(serializers.Serializer):
    booking_id = serializers.UUIDField()
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    comment = serializers.CharField(max_length=1500, required=False, allow_blank=True, default="")


class PublicReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "car", "rating", "title", "comment", "author_name", "created_at"]


class StaffReviewSerializer(PublicReviewSerializer):
    class Meta(PublicReviewSerializer.Meta):
        fields = PublicReviewSerializer.Meta.fields + ["status", "booking"]
