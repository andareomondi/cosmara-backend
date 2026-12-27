from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.payments import providers
from apps.payments.models import Payment, PaymentEvent
from apps.payments.phone import normalize_ke_phone


def start_payment(target, purpose, amount, phone, provider="mpesa", description="Cosmara payment"):
    """Create a pending Payment and ask the provider to collect it.

    On provider failure the Payment is marked failed and the target is told, then a BusinessError
    is raised so the caller can show a message. Customers can retry from the same record.
    """
    amount = Decimal(amount)
    if amount <= 0:
        raise BusinessError("There is nothing to pay.", code="nothing_to_pay")
    payer = normalize_ke_phone(phone) if provider == "mpesa" else ""
    with transaction.atomic():
        payment = Payment.objects.create(
            content_type=ContentType.objects.get_for_model(target),
            object_id=target.pk,
            purpose=purpose,
            provider=provider,
            amount=amount,
            payer_phone=payer,
            push_attempts=1,
            last_push_at=timezone.now(),
        )
    try:
        if provider == "mpesa":
            checkout_id = providers.mpesa_client().stk_push(payer, amount, str(payment.id), description)
            payment.provider_reference = checkout_id
            payment.save(update_fields=["provider_reference", "updated_at"])
        else:
            raise BusinessError("Use the card checkout for this payment.", code="wrong_flow")
    except (providers.ProviderError, Exception) as exc:
        if isinstance(exc, BusinessError):
            raise
        reason = str(exc) if isinstance(exc, providers.ProviderError) else "Payment could not be started."
        apply_result(payment, success=False, reason=reason)
        raise BusinessError(reason, code="payment_not_started")
    return payment


def retry_push(target, purpose, phone):
    """Send the STK push again for the target's most recent pending payment, capped at the attempt limit."""
    ct = ContentType.objects.get_for_model(target)
    payment = Payment.objects.filter(content_type=ct, object_id=target.pk, purpose=purpose).order_by("-created_at").first()
    if payment is None:
        raise BusinessError("No payment to retry.", code="nothing_to_pay")
    if payment.push_attempts >= settings.MAX_PAYMENT_ATTEMPTS:
        raise BusinessError("This payment has used all of its attempts. Contact us for help.", code="attempts_used")
    if payment.status == "paid":
        raise BusinessError("This is already paid.", code="already_paid")
    payer = normalize_ke_phone(phone)
    try:
        checkout_id = providers.mpesa_client().stk_push(payer, payment.amount, str(payment.id), purpose)
    except providers.ProviderError as exc:
        raise BusinessError(str(exc), code="payment_not_started")
    payment.payer_phone = payer
    payment.provider_reference = checkout_id
    payment.status = "pending"
    payment.push_attempts += 1
    payment.last_push_at = timezone.now()
    payment.save()
    return payment


def apply_result(payment, success, receipt="", reason="", paid_amount=None):
    """Apply a provider outcome to a payment and its target. Safe to call repeatedly."""
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status in ("paid", "failed", "refunded"):
            return locked
        target = locked.target
        if success:
            if paid_amount is not None and abs(Decimal(paid_amount) - locked.amount) > Decimal("0.5"):
                locked.failure_reason = f"Amount paid ({paid_amount}) does not match the amount due ({locked.amount}). Needs review."
                locked.save(update_fields=["failure_reason", "updated_at"])
                record("payment.amount_mismatch", "payment", locked.id, paid=str(paid_amount), due=str(locked.amount))
                return locked
            locked.status = "paid"
            locked.receipt_number = receipt
            locked.paid_at = timezone.now()
            locked.failure_reason = ""
            locked.save()
            target.on_payment_succeeded(locked)
        else:
            locked.status = "failed"
            locked.failure_reason = reason or "Payment failed."
            locked.save()
            target.on_payment_failed(locked, locked.failure_reason)
    return locked


def record_event(provider, external_id, payload):
    """Store a callback once. Returns (event, already_processed)."""
    event, created = PaymentEvent.objects.get_or_create(
        provider=provider, external_id=external_id, defaults={"payload": payload}
    )
    return event, (not created and event.processed_at is not None)


def mark_event_processed(event):
    event.processed_at = timezone.now()
    event.save(update_fields=["processed_at"])
