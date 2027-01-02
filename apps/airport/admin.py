from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import AirportPickup, AirportPickupRate


@admin.register(AirportPickupRate)
class AirportPickupRateAdmin(BaseAdmin):
    list_display = ("airport_code", "airport_name", "destination", "fare_amount", "currency", "is_active")
    list_filter = ("is_active", "currency")
    search_fields = ("airport_code", "airport_name", "destination")
    list_editable = ("fare_amount", "is_active")


@admin.register(AirportPickup)
class AirportPickupAdmin(BaseAdmin):
    list_display = ("airport_code", "destination", "arrival_at", "customer", "status", "payment_status", "fare_amount")
    list_filter = ("status", "payment_status", "airport_code")
    search_fields = ("customer__email", "contact_phone", "flight_number", "destination")
    date_hierarchy = "arrival_at"
    raw_id_fields = ("customer", "rate")
    readonly_fields = ("paid_amount", "payment_failure_reason")
