from django.conf import settings
from django.http import HttpResponseRedirect
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import BusinessError
from apps.payments import providers, services
from apps.payments.adapters import ADAPTERS
from apps.payments.models import PaymentEvent
from apps.payments.services import UnknownPayment


class PaymentStateSerializer(serializers.Serializer):
    state = serializers.CharField(help_text="none, pending, paid, failed, refunded or sent")
    reference = serializers.CharField(required=False)
    amount = serializers.IntegerField(required=False)
    authorization_url = serializers.URLField(required=False, allow_null=True)
    receipt_number = serializers.CharField(required=False, allow_null=True)


class PaymentPhoneSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)


class PaymentStatusView(APIView):
    """Poll the latest checkout for a record. Pending checkouts are verified with Paystack."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=PaymentStateSerializer)
    def get(self, request, kind, record_id):
        if kind not in ADAPTERS:
            raise BusinessError("Unknown payment kind.", code="invalid_kind")
        return Response(services.status(request.user, kind, record_id))


class PaymentResendView(APIView):
    """Start a fresh checkout for a record that is still payable."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=PaymentPhoneSerializer, responses=PaymentStateSerializer)
    def post(self, request, kind, record_id):
        s = PaymentPhoneSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if kind not in ADAPTERS:
            raise BusinessError("Unknown payment kind.", code="invalid_kind")
        return Response(services.resend(request.user, kind, record_id, phone=s.validated_data.get("phone")))


class PaystackCallbackView(APIView):
    """Where Paystack sends the browser after checkout. Verifies the transaction, then redirects to the app."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(exclude=True)
    def get(self, request):
        reference = request.query_params.get("reference") or request.query_params.get("trxref")
        target = self._target(request)
        if not reference:
            return HttpResponseRedirect(f"{target}?payment=failed&reason=missing_reference")
        try:
            payment = services._verify_and_apply(reference)
        except UnknownPayment:
            return HttpResponseRedirect(f"{target}?payment=failed&reason=unrecognized")
        except providers.ProviderError:
            return HttpResponseRedirect(f"{target}?payment=failed&reason=error")
        if payment.status == "paid":
            outcome = "success"
        elif payment.status == "pending":
            outcome = "pending"
        else:
            outcome = "failed"
        dest = f"{settings.FRONTEND_URL.rstrip('/')}/facilitator" if payment.kind == "facilitator" \
            else f"{settings.FRONTEND_URL.rstrip('/')}/dashboard"
        return HttpResponseRedirect(f"{dest}?payment={outcome}")

    def _target(self, request):
        return f"{settings.FRONTEND_URL.rstrip('/')}/dashboard"


class PaystackWebhookView(APIView):
    """Paystack's server-to-server notification. Signed with HMAC-SHA512 and stored before it is acted on."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(exclude=True)
    def post(self, request):
        raw = request.body
        if not providers.signature_valid(raw, request.headers.get("X-Paystack-Signature", "")):
            return Response({"detail": "Invalid signature."}, status=401)
        event = request.data
        data = event.get("data") or {}
        external_id = f"{event.get('event', '')}:{data.get('id') or data.get('reference', '')}"
        stored, created = PaymentEvent.objects.get_or_create(
            provider="paystack", external_id=external_id, defaults={"payload": event})
        if not created and stored.processed_at:
            return Response({"detail": "Already processed."})
        if event.get("event") in ("charge.success", "charge.failed", "transaction.success", "transaction.failed"):
            try:
                services.apply_transaction(data)
            except UnknownPayment:
                return Response({"detail": "Unknown payment."}, status=200)
        stored.processed_at = timezone.now()
        stored.save(update_fields=["processed_at"])
        return Response({"detail": "ok"})
