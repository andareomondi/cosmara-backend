from django.contrib.postgres.fields import ArrayField
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class Car(TimeStampedModel):
    TYPES = [("sedan", "Sedan"), ("suv", "SUV"), ("coupe", "Coupe"), ("hatchback", "Hatchback"), ("truck", "Truck")]
    TRANSMISSIONS = [("manual", "Manual"), ("automatic", "Automatic")]
    FUELS = [("petrol", "Petrol"), ("diesel", "Diesel"), ("hybrid", "Hybrid"), ("electric", "Electric")]

    name = models.CharField(max_length=120)
    model = models.CharField(max_length=120)
    year = models.PositiveSmallIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=0)
    reviews = models.PositiveIntegerField(default=0)
    image = models.URLField(blank=True)
    images = ArrayField(models.URLField(max_length=500), default=list, blank=True)
    type = models.CharField(max_length=20, choices=TYPES, blank=True)
    seats = models.PositiveSmallIntegerField()
    transmission = models.CharField(max_length=10, choices=TRANSMISSIONS)
    fuel = models.CharField(max_length=10, choices=FUELS)
    fuel_consumption = models.CharField(max_length=60, blank=True)
    features = ArrayField(models.CharField(max_length=80), default=list, blank=True)
    description = models.TextField(blank=True)
    available = models.BooleanField(default=True)
    chauffeured = models.BooleanField(default=False)
    partner = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="cars")
    partner_payout_per_day = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["name", "model"]

    def __str__(self):
        return f"{self.name} {self.model} ({self.year})"
