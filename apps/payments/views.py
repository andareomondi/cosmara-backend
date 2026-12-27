import json
from decimal import Decimal

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.payments import providers, services
from apps.payments.models import Payment


def _ack():
    # Providers retry until they get a 200, so we acknowledge everything we have stored.
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"}, status=status.HTTP_200_OK)


class MpesaCallbackView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "webhook"

    def post(self, request):
        body = request.data if isinstance(request.data, dict) else {}
        stk = body.get("Body", {}).get("stkCallback", {})
        checkout_id = stk.get("CheckoutRequestID")
        if not checkout_id:
            return _ack()

        event, already_done = services.record_event("mpesa", checkout_id, body)
        if already_done:
            return _ack()

        payment = Payment.objects.filter(provider="mpesa", provider_reference=checkout_id).first()
        if payment is None:
            return _ack()

        items = {
            item.get("Name"): item.get("Value")
            for item in stk.get("CallbackMetadata", {}).get("Item", [])
        }
        success = str(stk.get("ResultCode")) == "0"
        services.apply_result(
            payment,
            success=success,
            receipt=str(items.get("MpesaReceiptNumber", "")),
            reason=stk.get("ResultDesc", ""),
            paid_amount=items.get("Amount"),
        )
        services.mark_event_processed(event)
        return _ack()


class PaystackWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_scope = "webhook"

    def post(self, request):
        raw = request.body
        signature = request.headers.get("X-Paystack-Signature", "")
        if not providers.PaystackClient.signature_valid(raw, signature, settings.PAYSTACK_SECRET_KEY):
            return Response({"detail": "Invalid signature."}, status=status.HTTP_401_UNAUTHORIZED)

        body = json.loads(raw or b"{}")
        if body.get("event") != "charge.success":
            return _ack()
        data = body.get("data", {})
        reference = str(data.get("reference", ""))
        event, already_done = services.record_event("paystack", str(data.get("id", reference)), body)
        if already_done or not reference:
            return _ack()

        payment = Payment.objects.filter(provider="paystack", provider_reference=reference).first()
        if payment is None:
            return _ack()
        services.apply_result(
            payment,
            success=data.get("status") == "success",
            receipt=str(data.get("id", "")),
            reason=data.get("gateway_response", ""),
            paid_amount=Decimal(str(data.get("amount", 0))) / 100,
        )
        services.mark_event_processed(event)
        return _ack()
