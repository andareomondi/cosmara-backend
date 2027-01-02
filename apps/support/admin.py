from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import SupportRequest


@admin.register(SupportRequest)
class SupportRequestAdmin(BaseAdmin):
    list_display = ("subject", "category", "created_at")
    list_filter = ("category",)
    search_fields = ("subject", "message")
    date_hierarchy = "created_at"
