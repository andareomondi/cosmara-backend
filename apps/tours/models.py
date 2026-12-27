from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class Tour(TimeStampedModel):
    CATEGORIES = [("Safari", "Safari"), ("Day trip", "Day trip"), ("Nature", "Nature"), ("Coast", "Coast")]

    slug = models.SlugField(max_length=100, unique=True)
    title = models.CharField(max_length=120)
    location = models.CharField(max_length=120)
    duration = models.CharField(max_length=80)
    category = models.CharField(max_length=20, choices=CATEGORIES)
    description = models.TextField(max_length=1200)
    highlights = ArrayField(models.CharField(max_length=80), default=list)
    image_url = models.URLField(max_length=500)
    image_alt = models.CharField(max_length=240)
    color_palette = ArrayField(models.CharField(max_length=7), size=3, default=list)
    mood = models.CharField(max_length=60)
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0, validators=[MinValueValidator(0), MaxValueValidator(10000)])

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self):
        return self.title


class TourRequest(TimeStampedModel):
    STATUS = [("new", "New"), ("contacted", "Contacted"), ("awaiting_payment", "Awaiting payment"),
              ("paid", "Paid"), ("declined", "Declined"), ("cancelled", "Cancelled")]
    PAYMENT_STATUS = [("not_started", "Not started"), ("pending", "Pending"), ("failed", "Failed"), ("paid", "Paid")]

    tour = models.ForeignKey(Tour, null=True, on_delete=models.SET_NULL, related_name="requests")
    tour_title = models.CharField(max_length=120)
    customer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="tour_requests")
    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField(max_length=254)
    contact_phone = models.CharField(max_length=20)
    travel_date = models.DateField()
    group_size = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(30)])
    customer_notes = models.TextField(blank=True)
    itinerary_details = models.TextField(blank=True)
    admin_notes = models.TextField(blank=True)
    final_amount = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="new", db_index=True)
    payment_status = models.CharField(max_length=12, choices=PAYMENT_STATUS, default="not_started")
    payment_attempts = models.PositiveSmallIntegerField(default=0)
    payment_failure_reason = models.TextField(blank=True)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
