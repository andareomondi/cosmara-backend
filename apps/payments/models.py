from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.core.models import TimeStampedModel


class Payment(TimeStampedModel):
    """One charge against any payable record: a booking, airport pickup, wedding quote, tour or shop order.

    Replaces the mpesa_* and paystack columns that were copied across five tables.
    """

    PROVIDERS = [("mpesa", "M-Pesa"), ("paystack", "Paystack")]
    STATUS = [("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed"), ("refunded", "Refunded")]

    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.UUIDField()
    target = GenericForeignKey("content_type", "object_id")
    purpose = models.CharField(max_length=20)
    provider = models.CharField(max_length=10, choices=PROVIDERS)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="KES")
    status = models.CharField(max_length=10, choices=STATUS, default="pending", db_index=True)
    provider_reference = models.CharField(max_length=120, unique=True, null=True, blank=True)
    receipt_number = models.CharField(max_length=60, blank=True)
    payer_phone = models.CharField(max_length=20, blank=True)
    failure_reason = models.TextField(blank=True)
    push_attempts = models.PositiveSmallIntegerField(default=0)
    last_push_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["content_type", "object_id"])]
        ordering = ["-created_at"]


class PaymentEvent(models.Model):
    """Raw provider callbacks, stored before we act on them. Makes webhooks replayable and idempotent."""

    id = models.BigAutoField(primary_key=True)
    provider = models.CharField(max_length=10)
    external_id = models.CharField(max_length=160)
    payload = models.JSONField()
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["provider", "external_id"], name="unique_payment_event"),
        ]
