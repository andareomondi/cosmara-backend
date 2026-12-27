from django.db import models

from apps.core.models import TimeStampedModel


class SupportRequest(TimeStampedModel):
    subject = models.CharField(max_length=200, blank=True)
    category = models.CharField(max_length=60, blank=True)
    message = models.TextField(blank=True)
    contact_name = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["-created_at"]
