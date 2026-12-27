from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessError
from apps.core.permissions import IsStaff
from apps.tours import services
from apps.tours.models import Tour, TourRequest


class TourSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tour
        fields = ["id", "title", "slug", "description", "base_price", "cover_image_key"]


class TourRequestCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20)
    travel_date = serializers.DateField()
    party_size = serializers.IntegerField(min_value=1, max_value=200, default=1)
    details = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    website = serializers.CharField(required=False, allow_blank=True, default="", write_only=True)


class TourListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = TourSerializer
    pagination_class = None

    def get_queryset(self):
        return Tour.objects.filter(is_published=True)


class TourRequestCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "public_write"

    def post(self, request, slug):
        tour = Tour.objects.filter(slug=slug, is_published=True).first()
        if tour is None:
            raise BusinessError("Tour not found.", code="not_found")
        s = TourRequestCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data
        if data.pop("website", ""):
            return Response({"detail": "Thanks, we will be in touch."}, status=201)
        services.create_request(tour, **data)
        return Response({"detail": "Thanks, we will be in touch."}, status=201)


class StaffTourRequestListView(generics.ListAPIView):
    permission_classes = [IsStaff]

    class _Serializer(serializers.ModelSerializer):
        tour = serializers.CharField(source="tour.title", read_only=True)

        class Meta:
            model = TourRequest
            fields = ["id", "tour", "name", "email", "phone", "travel_date", "party_size", "details",
                      "status", "final_amount", "payment_status", "payment_attempts", "created_at"]

    serializer_class = _Serializer
    queryset = TourRequest.objects.select_related("tour")
