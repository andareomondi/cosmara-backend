from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.core.models import TimeStampedModel

PAYMENT_KINDS = ["booking", "airport", "wedding", "tour", "facilitator", "shop"]


class PaymentQuerySet(models.QuerySet):
    def paid_for(self, target):
        ct = ContentType.objects.get_for_model(target)
        return self.filter(content_type=ct, object_id=target.pk, status="paid").exists()


class Payment(TimeStampedModel):
    """One Paystack checkout against a payable record. Settled from Paystack's verified result only."""

    STATUS = [("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed"), ("refunded", "Refunded")]

    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.UUIDField()
    target = GenericForeignKey("content_type", "object_id")
    kind = models.CharField(max_length=20, choices=[(k, k) for k in PAYMENT_KINDS])
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="KES")
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    reference = models.CharField(max_length=120, unique=True)
    access_code = models.CharField(max_length=120, blank=True)
    authorization_url = models.URLField(max_length=500, blank=True)
    payer_phone = models.CharField(max_length=20, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="payments_started")
    receipt_number = models.CharField(max_length=80, blank=True)
    failure_reason = models.TextField(blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    objects = PaymentQuerySet.as_manager()

    class Meta:
        indexes = [models.Index(fields=["content_type", "object_id"])]
        ordering = ["-created_at"]


class PaymentEvent(models.Model):
    """Raw Paystack webhooks, stored before we act on them. Makes webhooks replayable and idempotent."""

    id = models.BigAutoField(primary_key=True)
    provider = models.CharField(max_length=10, default="paystack")
    external_id = models.CharField(max_length=160)
    payload = models.JSONField()
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "external_id"], name="unique_payment_event"),
        ]
