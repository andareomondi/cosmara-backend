from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.core.permissions import IsSuperAdmin
from apps.payments import services as payments
from apps.payments.views import PaymentStateSerializer
from apps.weddings import services
from apps.weddings.models import WeddingEventRequest


class WeddingSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeddingEventRequest
        fields = ["id", "contact_name", "contact_email", "contact_phone", "event_date", "budget_min", "budget_max",
                  "car_count", "preferred_car_types", "color_scheme", "sample_car_ids", "venue", "notes", "status",
                  "contact_method", "quote_amount", "quote_notes", "payment_status", "payment_failure_reason",
                  "paid_amount", "payment_attempts", "created_at"]
        read_only_fields = ["id", "status", "contact_method", "quote_amount", "quote_notes", "payment_status",
                            "payment_failure_reason", "paid_amount", "payment_attempts", "created_at"]


class StaffWeddingSerializer(WeddingSerializer):
    class Meta(WeddingSerializer.Meta):
        fields = WeddingSerializer.Meta.fields + ["customer", "admin_notes"]
        read_only_fields = WeddingSerializer.Meta.read_only_fields + ["customer"]


class WeddingCreateSerializer(serializers.Serializer):
    contact_name = serializers.CharField(min_length=2, max_length=120)
    contact_email = serializers.EmailField(max_length=254)
    contact_phone = serializers.CharField(min_length=9, max_length=20)
    event_date = serializers.DateField()
    budget_min = serializers.IntegerField(min_value=1)
    budget_max = serializers.IntegerField(min_value=1)
    car_count = serializers.IntegerField(min_value=1, max_value=30)
    preferred_car_types = serializers.ListField(child=serializers.CharField(max_length=40), min_length=1,
                                                max_length=8)
    color_scheme = serializers.CharField(min_length=2, max_length=120)
    sample_car_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list,
                                           max_length=12)
    venue = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    notes = serializers.CharField(max_length=1500, required=False, allow_blank=True, default="")


class WeddingCreateView(APIView):
    """Submit an event transport enquiry. Signing in links it to your account so you can track it."""

    permission_classes = [AllowAny]

    @extend_schema(request=WeddingCreateSerializer, responses=WeddingSerializer)
    def post(self, request):
        s = WeddingCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = request.user if request.user.is_authenticated else None
        req = services.create_request(user, **s.validated_data)
        return Response(WeddingSerializer(req).data, status=201)


class MyWeddingsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = WeddingSerializer

    def get_queryset(self):
        return WeddingEventRequest.objects.filter(customer=self.request.user)


class MyWeddingCancelView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=WeddingSerializer)
    def post(self, request, pk):
        req = get_object_or_404(WeddingEventRequest, pk=pk, customer=request.user)
        req = services.close_enquiry(request.user, req, "cancelled")
        return Response(WeddingSerializer(req).data)


class WeddingPayView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None)
    @extend_schema(request=None, responses=PaymentStateSerializer)
    def post(self, request, pk):
        get_object_or_404(WeddingEventRequest, pk=pk, customer=request.user)
        return Response(payments.initiate(request.user, "wedding", pk, phone=request.data.get("phone")))


class StaffWeddingListView(generics.ListAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffWeddingSerializer
    queryset = WeddingEventRequest.objects.select_related("customer")


class StaffWeddingDetailView(generics.RetrieveAPIView):
    permission_classes = [IsSuperAdmin]
    serializer_class = StaffWeddingSerializer
    queryset = WeddingEventRequest.objects.select_related("customer")


class StaffWeddingContactedView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=None, responses=StaffWeddingSerializer)
    def post(self, request, pk):
        s = _ContactSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = get_object_or_404(WeddingEventRequest, pk=pk)
        req = services.mark_contacted(request.user, req, s.validated_data["contact_method"],
                                      s.validated_data.get("admin_notes"))
        return Response(StaffWeddingSerializer(req).data)


class _ContactSerializer(serializers.Serializer):
    contact_method = serializers.ChoiceField(choices=["email", "whatsapp", "call"])
    admin_notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class _QuoteSerializer(serializers.Serializer):
    amount = serializers.IntegerField(min_value=1)
    quote_notes = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    admin_notes = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class StaffWeddingQuoteView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=_QuoteSerializer, responses=StaffWeddingSerializer)
    def post(self, request, pk):
        s = _QuoteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = get_object_or_404(WeddingEventRequest, pk=pk)
        d = s.validated_data
        req = services.save_quote(request.user, req, d["amount"], d["quote_notes"], d.get("admin_notes"))
        return Response(StaffWeddingSerializer(req).data)


class _CloseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["cancelled", "spam"])


class StaffWeddingCloseView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=_CloseSerializer, responses=StaffWeddingSerializer)
    def post(self, request, pk):
        s = _CloseSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = get_object_or_404(WeddingEventRequest, pk=pk)
        req = services.close_enquiry(request.user, req, s.validated_data["status"])
        return Response(StaffWeddingSerializer(req).data)


class _NotesSerializer(serializers.Serializer):
    admin_notes = serializers.CharField(max_length=2000, allow_blank=True)


class StaffWeddingNotesView(APIView):
    permission_classes = [IsSuperAdmin]

    @extend_schema(request=_NotesSerializer, responses=StaffWeddingSerializer)
    def patch(self, request, pk):
        s = _NotesSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        req = get_object_or_404(WeddingEventRequest, pk=pk)
        if req.status in ("confirmed", "cancelled", "spam"):
            raise BusinessError("Notes are locked for this enquiry.", code="locked")
        req.admin_notes = s.validated_data["admin_notes"]
        req.save(update_fields=["admin_notes", "updated_at"])
        record("wedding.notes_updated", "wedding_event", req.pk, actor=request.user)
        return Response(StaffWeddingSerializer(req).data)
