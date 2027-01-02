from django.contrib import admin

from apps.core.admin import BaseAdmin, ReadOnlyAdmin

from .models import Payment, PaymentEvent


@admin.register(Payment)
class PaymentAdmin(BaseAdmin):
    list_display = ("reference", "kind", "amount", "currency", "status", "paid_at", "created_at")
    list_filter = ("status", "kind", "currency")
    search_fields = ("reference", "receipt_number", "payer_phone")
    date_hierarchy = "created_at"
    readonly_fields = ("reference", "access_code", "authorization_url", "paid_at", "created_at", "updated_at")


@admin.register(PaymentEvent)
class PaymentEventAdmin(ReadOnlyAdmin):
    list_display = ("provider", "external_id", "received_at", "processed_at")
    list_filter = ("provider",)
    search_fields = ("external_id",)
    exclude = ("payload",)
