from django.db import models

from apps.core.models import TimeStampedModel


class GalleryEvent(TimeStampedModel):
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    event_date = models.DateField(null=True, blank=True)
    image_url = models.URLField(max_length=600)

    class Meta:
        ordering = ["-event_date", "-created_at"]
