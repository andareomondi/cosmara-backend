from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import WeddingEventRequest


@admin.register(WeddingEventRequest)
class WeddingEventRequestAdmin(BaseAdmin):
    list_display = ("contact_name", "event_date", "status", "payment_status", "quote_amount", "created_at")
    list_filter = ("status", "payment_status")
    search_fields = ("contact_name", "contact_email", "contact_phone", "venue")
    date_hierarchy = "event_date"
    raw_id_fields = ("customer",)
    readonly_fields = ("payment_failure_reason", "paid_amount", "payment_attempts")
