from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsSuperAdmin
from apps.payments import services as payments
from apps.payments.views import PaymentStateSerializer
from apps.tours import services
from apps.tours.models import Tour, TourRequest


class TourSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tour
        fields = ["id", "slug", "title", "location", "duration", "category", "description", "highlights",
                  "image_url", "image_alt", "color_palette", "mood", "is_featured", "sort_order"]


class StaffTourSerializer(TourSerializer):
    class Meta(TourSerializer.Meta):
        fields = TourSerializer.Meta.fields + ["is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class TourRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = TourRequest
        fields = ["id", "tour", "tour_title", "contact_name", "contact_email", "contact_phone", "travel_date",
                  "group_size", "customer_notes", "status", "final_amount", "payment_status",
                  "payment_failure_reason", "paid_amount", "created_at"]
        read_only_fields = ["id", "tour", "tour_title", "status", "final_amount", "payment_status",
                            "payment_failure_reason", "paid_amount", "created_at"]


class StaffTourRequestSerializer(TourRequestSerializer):
    class Meta(TourRequestSerializer.Meta):
        fields = TourRequestSerializer.Meta.fields + ["customer", "itinerary_details", "admin_notes",
                                                      "payment_attempts"]


class TourRequestCreateSerializer(serializers.Serializer):
    contact_name = serializers.CharField(min_length=2, max_length=120)
    contact_email = serializers.EmailField(max_length=254)
    contact_phone = serializers.RegexField(r"^\+?[0-9]{9,15}$")
    travel_date = serializers.DateField()
    group_size = serializers.IntegerField(min_value=1, max_value=30)
    customer_notes = serializers.CharField(max_length=1500, required=False, allow_blank=True, default="")


class TourListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = TourSerializer
    pagination_class = None

    def get_queryset(self):
        return Tour.objects.filter(is_active=True)


class TourRequestCreateView(APIView):
    """Request a tour. You must be signed in so the request appears under your account."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=TourRequestCreateSerializer, responses=TourRequestSerializer)
    def post(self, request, slug):
        s = TourRequestCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = services.create_request(request.user, slug, **s.validated_data)
        return Response(TourRequestSerializer(req).data, status=201)


class MyTourRequestsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = TourRequestSerializer

    def get_queryset(self):
        return TourRequest.objects.filter(customer=self.request.user)


class TourPayView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None)
    @extend_schema(request=None, responses=PaymentStateSerializer)
    def post(self, request, pk):
        get_object_or_404(TourRequest, pk=pk, customer=request.user)
        return Response(payments.initiate(request.user, "tour", pk, phone=request.data.get("phone")))


class StaffTourListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffTourSerializer
    queryset = Tour.objects.all()
    pagination_class = None


class StaffTourDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffTourSerializer
    queryset = Tour.objects.all()


class StaffTourRequestListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffTourRequestSerializer
    queryset = TourRequest.objects.select_related("tour", "customer")


class _DetailsSerializer(serializers.Serializer):
    itinerary_details = serializers.CharField(max_length=5000, required=False, allow_blank=True, default="")
    admin_notes = serializers.CharField(max_length=3000, required=False, allow_blank=True, default="")
    final_amount = serializers.IntegerField(min_value=0, required=False, allow_null=True, default=None)
    ready_for_payment = serializers.BooleanField(default=False)


class StaffTourDetailsView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=_DetailsSerializer, responses=StaffTourRequestSerializer)
    def patch(self, request, pk):
        s = _DetailsSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = get_object_or_404(TourRequest, pk=pk)
        req = services.staff_update_details(request.user, req, **s.validated_data)
        return Response(StaffTourRequestSerializer(req).data)


class _StatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["contacted", "declined", "cancelled"])


class StaffTourStatusView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=_StatusSerializer, responses=StaffTourRequestSerializer)
    def patch(self, request, pk):
        s = _StatusSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = get_object_or_404(TourRequest, pk=pk)
        req = services.staff_set_status(request.user, req, s.validated_data["status"])
        return Response(StaffTourRequestSerializer(req).data)
