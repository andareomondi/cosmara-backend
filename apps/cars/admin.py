from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import Car


@admin.register(Car)
class CarAdmin(BaseAdmin):
    list_display = ("name", "model", "year", "type", "price", "available", "chauffeured", "partner")
    list_filter = ("type", "available", "chauffeured", "transmission", "fuel")
    list_editable = ("available", "price")
    search_fields = ("name", "model", "partner__email")
    raw_id_fields = ("partner",)
    readonly_fields = ("rating", "reviews", "created_at", "updated_at")
