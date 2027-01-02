from django.contrib import admin
from django.contrib.admin.models import LogEntry

from apps.core.models import AuditEvent


class BaseAdmin(admin.ModelAdmin):
    """Default admin options shared by every registered model."""

    list_per_page = 50
    save_on_top = True


class ReadOnlyAdmin(BaseAdmin):
    """For append-only records (audit, provider webhooks, order events, emails).

    Staff can look and search, never add, change or delete.
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditEvent)
class AuditEventAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "actor", "action", "entity_type", "entity_id")
    list_filter = ("action", "entity_type")
    search_fields = ("action", "entity_type", "entity_id", "actor__email")
    date_hierarchy = "created_at"
    readonly_fields = ("created_at", "actor", "action", "entity_type", "entity_id", "metadata")



@admin.register(LogEntry)
class AdminChangeHistoryAdmin(ReadOnlyAdmin):
    """Django's own record of every add, change and delete made through the admin."""

    list_display = ("action_time", "user", "content_type", "object_repr", "action_flag")
    list_filter = ("action_flag", "content_type")
    search_fields = ("object_repr", "change_message", "user__email")
    date_hierarchy = "action_time"
