from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bookings.models import Booking
from apps.core.permissions import IsSuperAdmin
from apps.reviews import services
from apps.reviews.models import Review


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = ["id", "car", "booking", "rating", "title", "comment", "author_name", "status", "date"]
        read_only_fields = ["id", "car", "booking", "author_name", "status", "date"]


class StaffReviewSerializer(ReviewSerializer):
    car_name = serializers.SerializerMethodField()

    class Meta(ReviewSerializer.Meta):
        fields = ReviewSerializer.Meta.fields + ["customer", "car_name"]

    def get_car_name(self, obj):
        return f"{obj.car.name} {obj.car.model}".strip() if obj.car_id else "Unknown car"


class ReviewCreateSerializer(serializers.Serializer):
    booking_id = serializers.UUIDField()
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    comment = serializers.CharField(max_length=1500)


class RecentReviewsView(generics.ListAPIView):
    """Latest approved reviews across all cars."""

    permission_classes = [AllowAny]
    serializer_class = ReviewSerializer
    pagination_class = None

    def get_queryset(self):
        return Review.objects.filter(status="approved").order_by("-date")[:10]


class CarReviewsView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = ReviewSerializer

    def get_queryset(self):
        return Review.objects.filter(status="approved", car_id=self.kwargs["car_id"]).order_by("-date")


class ReviewCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=ReviewCreateSerializer, responses=ReviewSerializer)
    def post(self, request):
        s = ReviewCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        booking = get_object_or_404(Booking, pk=s.validated_data["booking_id"])
        review = services.submit_review(request.user, booking, s.validated_data["rating"],
                                        s.validated_data["comment"], s.validated_data["title"])
        return Response(ReviewSerializer(review).data, status=201)


class ReviewableBookingsView(APIView):
    """Your last 50 completed bookings, with any review already left."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=None)
    def get(self, request):
        rows = (Booking.objects.filter(customer=request.user, status="completed", car__isnull=False)
                .select_related("car").order_by("-pickup_date")[:50])
        data = []
        for b in rows:
            review = Review.objects.filter(booking=b).first()
            data.append({"booking_id": str(b.id), "car_name": str(b.car), "pickup_date": b.pickup_date,
                         "review_status": review.status if review else None,
                         "rating": review.rating if review else None})
        return Response(data)


class StaffPendingReviewsView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffReviewSerializer

    def get_queryset(self):
        return Review.objects.filter(status="pending").select_related("car", "customer").order_by("date")[:100]


class _ModerateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["approved", "rejected"])


class StaffReviewModerateView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=_ModerateSerializer, responses=StaffReviewSerializer)
    def post(self, request, pk):
        s = _ModerateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        review = get_object_or_404(Review, pk=pk)
        review = services.moderate(request.user, review, s.validated_data["status"])
        return Response(StaffReviewSerializer(review).data)
