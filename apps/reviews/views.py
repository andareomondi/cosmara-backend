from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsStaff
from apps.reviews import services
from apps.reviews.models import Review
from apps.reviews.serializers import (
    PublicReviewSerializer,
    ReviewCreateSerializer,
    StaffReviewSerializer,
)


class RecentReviewsView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicReviewSerializer
    pagination_class = None

    def get_queryset(self):
        return Review.objects.filter(status="approved").order_by("-created_at")[:6]


class CarReviewsView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicReviewSerializer

    def get_queryset(self):
        return Review.objects.filter(car_id=self.kwargs["car_id"], status="approved").order_by("-created_at")


class ReviewCreateView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "public_write"

    def post(self, request):
        serializer = ReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = services.submit_review(request.user, **serializer.validated_data)
        return Response(PublicReviewSerializer(review).data, status=201)


class StaffReviewListView(generics.ListAPIView):
    permission_classes = [IsStaff]
    serializer_class = StaffReviewSerializer

    def get_queryset(self):
        qs = Review.objects.select_related("car").order_by("-created_at")
        status = self.request.query_params.get("status")
        return qs.filter(status=status) if status else qs


class StaffReviewModerateView(APIView):
    permission_classes = [IsStaff]

    def patch(self, request, pk):
        from apps.core.exceptions import BusinessError

        review = Review.objects.filter(pk=pk).first()
        if review is None:
            raise BusinessError("Review not found.", code="not_found")
        review = services.moderate_review(request.user, review, request.data.get("status"))
        return Response(StaffReviewSerializer(review).data)
