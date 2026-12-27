from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsStaff
from apps.support import services
from apps.support.models import SupportRequest


class SupportSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    category = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    message = serializers.CharField(max_length=4000)
    contact_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    contact_email = serializers.EmailField(required=False, allow_blank=True, default="")
    contact_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    website = serializers.CharField(required=False, allow_blank=True, default="", write_only=True)  # honeypot


class SupportCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "public_write"

    def post(self, request):
        serializer = SupportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data.pop("website", ""):
            # A bot filled the hidden field. Pretend success and store nothing.
            return Response({"detail": "Thanks, we have your message."}, status=201)
        services.create_support_request(**data)
        return Response({"detail": "Thanks, we have your message."}, status=201)


class StaffSupportListView(generics.ListAPIView):
    permission_classes = [IsStaff]

    class _Serializer(serializers.ModelSerializer):
        class Meta:
            model = SupportRequest
            fields = ["id", "subject", "category", "message", "contact_name", "contact_email",
                      "contact_phone", "created_at"]

    serializer_class = _Serializer
    queryset = SupportRequest.objects.all()
