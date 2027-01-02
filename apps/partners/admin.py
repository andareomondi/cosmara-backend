from django.contrib import admin

from apps.core.admin import BaseAdmin

from .models import PartnerApplication, PartnerCarSubmission


class PartnerCarSubmissionInline(admin.TabularInline):
    model = PartnerCarSubmission
    extra = 0
    fields = ("position", "manufacturer", "model", "year", "payout_per_day", "approved_car")
    readonly_fields = ("approved_car",)


@admin.register(PartnerApplication)
class PartnerApplicationAdmin(BaseAdmin):
    list_display = ("last_name", "first_name", "email", "status", "car_count", "submitted_at", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("first_name", "last_name", "email", "phone")
    raw_id_fields = ("user", "reviewed_by")
    readonly_fields = ("submitted_at", "reviewed_at", "reviewed_by")
    inlines = [PartnerCarSubmissionInline]


@admin.register(PartnerCarSubmission)
class PartnerCarSubmissionAdmin(BaseAdmin):
    list_display = ("application", "manufacturer", "model", "year", "payout_per_day", "approved_car")
    search_fields = ("manufacturer", "model", "application__email")
    raw_id_fields = ("application", "approved_car")
