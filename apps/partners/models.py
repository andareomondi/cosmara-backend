from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import TimeStampedModel


class PartnerApplication(TimeStampedModel):
    STATUS = [("draft", "Draft"), ("submitted", "Submitted"), ("approved", "Approved"), ("rejected", "Rejected")]

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="partner_applications")
    status = models.CharField(max_length=12, choices=STATUS, default="draft", db_index=True)
    current_step = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1),
                                                                           MaxValueValidator(3)])
    first_name = models.CharField(max_length=80, blank=True)
    last_name = models.CharField(max_length=80, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    car_count = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1),
                                                                        MaxValueValidator(10)])
    agreed_to_review = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="reviewed_partner_applications")
    review_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class PartnerCarSubmission(TimeStampedModel):
    TYPES = [("sedan", "Sedan"), ("suv", "SUV"), ("coupe", "Coupe"), ("hatchback", "Hatchback"), ("truck", "Truck")]

    application = models.ForeignKey(PartnerApplication, on_delete=models.CASCADE, related_name="cars")
    position = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    manufacturer = models.CharField(max_length=60, blank=True)
    model = models.CharField(max_length=60, blank=True)
    year = models.PositiveSmallIntegerField(null=True, blank=True)
    type = models.CharField(max_length=20, choices=TYPES, blank=True)
    transmission = models.CharField(max_length=10, blank=True)
    fuel = models.CharField(max_length=10, blank=True)
    seats = models.PositiveSmallIntegerField(null=True, blank=True)
    payout_per_day = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    fuel_consumption = models.CharField(max_length=60, blank=True)
    features = ArrayField(models.CharField(max_length=80), default=list, blank=True)
    description = models.TextField(blank=True)
    images = ArrayField(models.CharField(max_length=500), default=list, blank=True)
    approved_car = models.OneToOneField("cars.Car", null=True, blank=True, on_delete=models.SET_NULL,
                                        related_name="partner_submission")

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["application", "position"], name="unique_partner_car_position")]
