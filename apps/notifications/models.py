from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class EmailMessage(TimeStampedModel):
    """Outbox. Every email is written here in the same transaction as the change that caused it,
    then sent by the send_pending_emails job. The unique idempotency key means a retry can never
    send the same email twice."""

    STATUS = [("queued", "Queued"), ("sent", "Sent"), ("failed", "Failed")]

    idempotency_key = models.CharField(max_length=200, unique=True)
    to = models.EmailField()
    subject = models.CharField(max_length=255)
    html = models.TextField()
    text = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="queued", db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now, db_index=True)
    last_error = models.TextField(blank=True)
    provider_id = models.CharField(max_length=120, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
