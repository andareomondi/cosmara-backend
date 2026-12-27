from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class AirportPickupRate(TimeStampedModel):
    airport_code = models.CharField(max_length=10)
    airport_name = models.CharField(max_length=120)
    destination = models.CharField(max_length=120)
    fare_amount = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    currency = models.CharField(max_length=3, default="KES", editable=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["airport_name", "destination"]


class AirportPickup(TimeStampedModel):
    STATUS = [
        ("pending_payment", "Pending payment"),
        ("payment_failed", "Payment failed"),
        ("requested", "Requested"),
        ("accepted", "Accepted"),
        ("in_progress", "In progress"),
        ("completed", "Completed"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]
    PAYMENT_STATUS = [("pending", "Pending"), ("paid", "Paid"), ("failed", "Failed"), ("refunded", "Refunded")]

    customer = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="airport_pickups")
    rate = models.ForeignKey(AirportPickupRate, on_delete=models.PROTECT, related_name="pickups")
    airport_code = models.CharField(max_length=10)
    airport_name = models.CharField(max_length=120)
    destination = models.CharField(max_length=120)
    fare_amount = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="KES", editable=False)
    arrival_at = models.DateTimeField()
    flight_number = models.CharField(max_length=20, blank=True)
    passenger_count = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(30)])
    luggage_count = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(50)])
    contact_phone = models.CharField(max_length=20)
    customer_notes = models.TextField(blank=True)
    admin_notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default="pending_payment", db_index=True)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="pending")
    paid_amount = models.PositiveIntegerField(null=True, blank=True)
    payment_failure_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def on_payment_succeeded(self, payment):
        from apps.airport import services

        services.pickup_paid(self, payment)

    def on_payment_failed(self, payment, reason):
        from apps.airport import services

        services.pickup_payment_failed(self, payment, reason)
