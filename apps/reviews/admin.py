from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import Review


@admin.register(Review)
class ReviewAdmin(BaseAdmin):
    list_display = ("title", "car", "author_name", "rating", "status", "date")
    list_filter = ("status", "rating")
    list_editable = ("status",)
    search_fields = ("title", "comment", "author_name", "car__name")
    raw_id_fields = ("car", "customer", "booking")
