from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(BaseAdmin):
    list_display = ("id", "car", "customer", "pickup_date", "return_date", "status", "pay_now", "total_price")
    list_filter = ("status", "pay_now", "additional_fee_status")
    search_fields = ("customer__email", "car__name", "pickup_location", "return_location")
    date_hierarchy = "pickup_date"
    raw_id_fields = ("car", "customer")
    readonly_fields = ("payment_failure_reason", "days", "created_at", "updated_at")
