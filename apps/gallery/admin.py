from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import GalleryEvent


@admin.register(GalleryEvent)
class GalleryEventAdmin(BaseAdmin):
    list_display = ("title", "event_date", "created_at")
    search_fields = ("title", "description")
    date_hierarchy = "event_date"
