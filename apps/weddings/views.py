from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsStaff
from apps.weddings import services
from apps.weddings.models import WeddingEventRequest


class WeddingRequestSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=20)
    event_date = serializers.DateField()
    event_type = serializers.CharField(max_length=60)
    guest_count = serializers.IntegerField(min_value=1, max_value=10000, required=False, allow_null=True, default=None)
    location = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    details = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    website = serializers.CharField(required=False, allow_blank=True, default="", write_only=True)


class WeddingCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "public_write"

    def post(self, request):
        s = WeddingRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = s.validated_data
        if data.pop("website", ""):
            return Response({"detail": "Thanks, we will be in touch."}, status=201)
        services.create_request(**data)
        return Response({"detail": "Thanks, we will be in touch."}, status=201)


class StaffWeddingListView(generics.ListAPIView):
    permission_classes = [IsStaff]

    class _Serializer(serializers.ModelSerializer):
        class Meta:
            model = WeddingEventRequest
            fields = ["id", "name", "email", "phone", "event_date", "event_type", "guest_count", "location",
                      "details", "status", "quote_amount", "payment_status", "payment_attempts", "created_at"]

    serializer_class = _Serializer
    queryset = WeddingEventRequest.objects.all()
