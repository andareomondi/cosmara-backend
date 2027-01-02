from django.contrib import admin

from apps.core.admin import ReadOnlyAdmin

from .models import EmailMessage


@admin.register(EmailMessage)
class EmailMessageAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "to", "subject", "status", "attempts", "sent_at")
    list_filter = ("status",)
    search_fields = ("to", "subject", "idempotency_key", "provider_id")
    date_hierarchy = "created_at"
    exclude = ("html", "text")
