from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class WeddingEventRequest(TimeStampedModel):
    STATUS = [("new", "New"), ("contacted", "Contacted"), ("quoted", "Quoted"), ("confirmed", "Confirmed"),
              ("cancelled", "Cancelled"), ("spam", "Spam")]
    PAYMENT_STATUS = [("unpaid", "Unpaid"), ("pending", "Pending"), ("partial", "Partial"), ("paid", "Paid"),
                      ("failed", "Failed")]
    CONTACT_METHODS = [("email", "Email"), ("whatsapp", "WhatsApp"), ("call", "Call")]

    customer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="wedding_requests")
    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField(max_length=254)
    contact_phone = models.CharField(max_length=20)
    event_date = models.DateField()
    budget_min = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    budget_max = models.PositiveIntegerField()
    car_count = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(30)])
    preferred_car_types = models.JSONField(default=list, blank=True)
    color_scheme = models.CharField(max_length=120)
    sample_car_ids = models.JSONField(default=list, blank=True)
    venue = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="new", db_index=True)
    admin_notes = models.TextField(blank=True)
    contact_method = models.CharField(max_length=10, choices=CONTACT_METHODS, blank=True)
    quote_amount = models.PositiveIntegerField(null=True, blank=True)
    quote_notes = models.TextField(blank=True)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="unpaid")
    payment_failure_reason = models.TextField(blank=True)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    payment_attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
