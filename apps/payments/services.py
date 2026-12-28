import secrets
from decimal import Decimal

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils import timezone

from apps.core.audit import record
from apps.core.exceptions import BusinessError
from apps.payments import providers
from apps.payments.adapters import ADAPTERS, owner_matches
from apps.payments.models import Payment


class UnknownPayment(Exception):
    pass


def _adapter(kind):
    adapter = ADAPTERS.get(kind)
    if adapter is None:
        raise BusinessError(f"Unknown payment kind: {kind}", code="invalid_kind")
    return adapter


def _load(kind, record_id):
    adapter = _adapter(kind)
    obj = adapter.model().objects.filter(pk=record_id).first()
    if obj is None:
        raise BusinessError("Record not found.", code="not_found")
    return adapter, obj


def _may_act(actor, kind, adapter, obj):
    if actor.role == "super_admin":
        return True
    if kind == "facilitator":
        return actor.role == "facilitator"
    return owner_matches(adapter, obj, actor)


def _state(payment):
    if payment is None:
        return {"state": "none"}
    return {
        "state": payment.status,
        "reference": payment.reference,
        "amount": int(payment.amount),
        "authorization_url": payment.authorization_url or None,
        "receipt_number": payment.receipt_number or None,
        "failure_reason": payment.failure_reason or None,
    }


def initiate(actor, kind, record_id, phone=None):
    """Open a Paystack checkout for a record. The amount always comes from the record, never from the client."""
    adapter, obj = _load(kind, record_id)
    if not _may_act(actor, kind, adapter, obj):
        raise BusinessError("You are not authorized to pay this record.", code="forbidden")
    if Payment.objects.paid_for(obj):
        return {"state": "paid", "already_paid": True}
    if not adapter.can_pay(obj):
        raise BusinessError("This record can no longer be paid.", code="not_payable")
    amount = int(adapter.due(obj) or 0)
    if amount <= 0:
        raise BusinessError("There is nothing to pay.", code="invalid_amount")
    email = _payer_email(kind, obj) or actor.email
    if not email:
        raise BusinessError("An email address is required for payment.", code="email_required")

    reference = f"cosmara-{kind}-{str(obj.pk)[:8]}-{secrets.token_hex(6)}"
    with transaction.atomic():
        payment = Payment.objects.create(
            target=obj, kind=kind, amount=Decimal(amount), reference=reference, payer_phone=phone or "",
            created_by=actor,
        )
        adapter.on_opened(obj, payment)
    try:
        url, access_code = providers.initialize(
            email=email, amount_kes=amount, reference=reference, callback_url=_callback_url(),
            metadata={"payment_kind": kind, "record_id": str(obj.pk), "expected_kes": amount,
                      "phone": phone or ""},
        )
    except providers.ProviderError as exc:
        payment.status = "failed"
        payment.failure_reason = str(exc)[:500]
        payment.save(update_fields=["status", "failure_reason", "updated_at"])
        raise BusinessError(str(exc), code="provider_error")
    payment.authorization_url = url
    payment.access_code = access_code
    payment.save(update_fields=["authorization_url", "access_code", "updated_at"])
    record("payment.opened", "payment", payment.id, actor=actor, kind=kind)
    return _state(payment) | {"state": "sent"}


def _payer_email(kind, obj):
    owner = getattr(obj, "customer", None)
    if owner and owner.email:
        return owner.email
    return getattr(obj, "contact_email", None) or getattr(obj, "email", None)


def _callback_url():
    return f"{settings.API_PUBLIC_URL.rstrip('/')}/api/v1/payments/paystack/callback/"


def latest_payment(kind, record_id):
    adapter, obj = _load(kind, record_id)
    ct = ContentType.objects.get_for_model(obj)
    return Payment.objects.filter(content_type=ct, object_id=obj.pk).order_by("-created_at").first()


def status(actor, kind, record_id):
    """Poll the latest checkout. A pending checkout is verified with Paystack first."""
    adapter, obj = _load(kind, record_id)
    if not _may_act(actor, kind, adapter, obj):
        raise BusinessError("You are not authorized to view this payment.", code="forbidden")
    payment = latest_payment(kind, record_id)
    if payment and payment.status == "pending":
        payment = _verify_and_apply(payment.reference)
    return _state(payment)


def resend(actor, kind, record_id, phone=None):
    return initiate(actor, kind, record_id, phone=phone)


def _verify_and_apply(reference):
    tx = providers.verify(reference)
    apply_transaction(tx)
    return Payment.objects.get(reference=reference)


def apply_transaction(tx):
    """Settle a Paystack transaction. Idempotent: a paid payment never changes state again."""
    reference = tx.get("reference")
    payment = Payment.objects.filter(reference=reference).first()
    if payment is None:
        raise UnknownPayment(reference)
    outcome = tx.get("status")
    if payment.status == "paid":
        return payment
    adapter = _adapter(payment.kind)
    obj = payment.target
    if outcome == "success":
        received = Decimal(tx.get("amount", 0)) / 100
        if received < payment.amount:
            _fail(payment, adapter, obj,
                  f"Paid KES {received:.0f} of KES {payment.amount:.0f} due. "
                  "Our team will contact you about the balance.")
            return payment
        with transaction.atomic():
            locked = Payment.objects.select_for_update().get(pk=payment.pk)
            if locked.status == "paid":
                return locked
            locked.status = "paid"
            locked.paid_at = timezone.now()
            locked.receipt_number = str(tx.get("id") or "")
            locked.failure_reason = ""
            locked.save(update_fields=["status", "paid_at", "receipt_number", "failure_reason", "updated_at"])
        adapter.on_paid(obj, locked)
        return locked
    if outcome in ("failed", "abandoned", "reversed"):
        _fail(payment, adapter, obj, f"The payment {outcome}.")
    return payment


def _fail(payment, adapter, obj, reason):
    with transaction.atomic():
        locked = Payment.objects.select_for_update().get(pk=payment.pk)
        if locked.status != "pending":
            return
        locked.status = "failed"
        locked.failure_reason = reason[:500]
        locked.save(update_fields=["status", "failure_reason", "updated_at"])
    adapter.on_failed(obj, locked, reason)
