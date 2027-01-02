from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsSuperAdmin
from apps.support import services
from apps.support.models import SupportRequest


class ContactSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=120)
    email = serializers.EmailField(max_length=254)
    subject = serializers.CharField(min_length=2, max_length=200)
    message = serializers.CharField(min_length=5, max_length=2000)
    captcha_token = serializers.CharField(max_length=2048, required=False, allow_blank=True, default="")
    website = serializers.CharField(required=False, allow_blank=True, default="", write_only=True,
                                    help_text="Hidden honeypot field. Leave empty.")


class ContactView(APIView):
    """Public contact form. Bots that fill the honeypot get a success response and nothing is stored."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "public_write"

    @extend_schema(request=ContactSerializer, responses={201: None})
    def post(self, request):
        # Same order as the live site: honeypot, then security check, then field validation.
        if request.data.get("website"):
            return Response({"saved": True}, status=201)
        services.verify_turnstile(request.data.get("captcha_token", ""), request.META.get("REMOTE_ADDR"))
        s = ContactSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        services.create_request(d["name"], d["email"], d["subject"], d["message"])
        return Response({"saved": True}, status=201)


class StaffSupportListView(generics.ListAPIView):
    # Contact messages are super-admin only (matches the previous Supabase policy).
    permission_classes = [IsSuperAdmin]

    class _Serializer(serializers.ModelSerializer):
        class Meta:
            model = SupportRequest
            fields = ["id", "subject", "category", "message", "created_at"]

    serializer_class = _Serializer
    queryset = SupportRequest.objects.all()
