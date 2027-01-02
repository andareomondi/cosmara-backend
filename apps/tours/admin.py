from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import Tour, TourRequest


@admin.register(Tour)
class TourAdmin(BaseAdmin):
    list_display = ("title", "location", "category", "is_featured", "is_active", "sort_order")
    list_filter = ("is_active", "is_featured", "category")
    list_editable = ("is_active", "is_featured", "sort_order")
    search_fields = ("title", "slug", "location")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(TourRequest)
class TourRequestAdmin(BaseAdmin):
    list_display = ("tour_title", "contact_name", "travel_date", "group_size", "status", "payment_status")
    list_filter = ("status", "payment_status")
    search_fields = ("contact_name", "contact_email", "contact_phone", "tour_title")
    date_hierarchy = "travel_date"
    raw_id_fields = ("tour", "customer")
    readonly_fields = ("payment_failure_reason", "paid_amount", "payment_attempts")
