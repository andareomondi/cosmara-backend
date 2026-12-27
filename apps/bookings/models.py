from django.db import models

from apps.core.models import TimeStampedModel


class Booking(TimeStampedModel):
    STATUS = [("pending", "Pending"), ("confirmed", "Confirmed"), ("completed", "Completed"),
              ("cancelled", "Cancelled"), ("failed", "Failed")]
    FEE_STATUS = [("pending", "Pending"), ("confirmed", "Confirmed"), ("failed", "Failed")]

    car = models.ForeignKey("cars.Car", null=True, on_delete=models.SET_NULL, related_name="bookings")
    customer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="bookings")
    pickup_date = models.DateTimeField()
    return_date = models.DateTimeField()
    pickup_location = models.CharField(max_length=200)
    return_location = models.CharField(max_length=200)
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, choices=STATUS, default="pending", db_index=True)
    insurance = models.BooleanField(default=False)
    additional_features = models.JSONField(default=list, blank=True)
    days = models.PositiveIntegerField(default=1)
    pay_now = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    payment_failure_reason = models.TextField(blank=True)
    additional_fee_status = models.CharField(max_length=10, choices=FEE_STATUS, blank=True)
    additional_fee_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    additional_fee_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["car", "pickup_date", "return_date"])]

    def __str__(self):
        return f"Booking {str(self.id)[:8]}"
