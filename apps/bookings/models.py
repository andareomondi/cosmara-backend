from django.contrib.postgres.fields import ArrayField
from django.db import models

from apps.core.models import TimeStampedModel


class Booking(TimeStampedModel):
    STATUS = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("failed", "Failed"),
    ]
    PAYMENT_STATUS = [("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed")]

    car = models.ForeignKey("cars.Car", on_delete=models.PROTECT, related_name="bookings")
    customer = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="bookings"
    )
    pickup_at = models.DateTimeField()
    return_at = models.DateTimeField()
    pickup_location = models.CharField(max_length=200)
    return_location = models.CharField(max_length=200)
    days = models.PositiveSmallIntegerField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    insurance = models.BooleanField(default=False)
    additional_features = ArrayField(models.CharField(max_length=80), default=list, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="pending", db_index=True)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="pending")
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    payment_failure_reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["car", "pickup_at", "return_at"])]

    def on_payment_succeeded(self, payment):
        from apps.bookings import services

        services.booking_paid(self, payment)

    def on_payment_failed(self, payment, reason):
        from apps.bookings import services

        services.booking_payment_failed(self, payment, reason)
