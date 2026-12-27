from django.db import models

from apps.core.models import TimeStampedModel


class Tour(TimeStampedModel):
    title = models.CharField(max_length=160)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    base_price = models.PositiveIntegerField(default=0)
    cover_image_key = models.CharField(max_length=300, blank=True)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["title"]


class TourRequest(TimeStampedModel):
    STATUS = [("new", "New"), ("contacted", "Contacted"), ("awaiting_payment", "Awaiting payment"),
              ("confirmed", "Confirmed"), ("cancelled", "Cancelled")]
    PAYMENT_STATUS = [("not_started", "Not started"), ("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed")]

    tour = models.ForeignKey(Tour, on_delete=models.PROTECT, related_name="requests")
    customer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="tour_requests")
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    travel_date = models.DateField()
    party_size = models.PositiveSmallIntegerField(default=1)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="new", db_index=True)
    final_amount = models.PositiveIntegerField(null=True, blank=True)
    payment_status = models.CharField(max_length=15, choices=PAYMENT_STATUS, default="not_started")
    payment_attempts = models.PositiveSmallIntegerField(default=0)
    admin_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
