from django.db import models

from apps.core.models import TimeStampedModel


class WeddingEventRequest(TimeStampedModel):
    STATUS = [
        ("new", "New"), ("contacted", "Contacted"), ("quoted", "Quoted"),
        ("confirmed", "Confirmed"), ("cancelled", "Cancelled"), ("spam", "Spam"),
    ]
    PAYMENT_STATUS = [("not_started", "Not started"), ("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed")]

    customer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="wedding_requests")
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    event_date = models.DateField()
    event_type = models.CharField(max_length=60)
    guest_count = models.PositiveIntegerField(null=True, blank=True)
    location = models.CharField(max_length=200, blank=True)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="new", db_index=True)
    quote_amount = models.PositiveIntegerField(null=True, blank=True)
    payment_status = models.CharField(max_length=15, choices=PAYMENT_STATUS, default="not_started")
    payment_attempts = models.PositiveSmallIntegerField(default=0)
    admin_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
