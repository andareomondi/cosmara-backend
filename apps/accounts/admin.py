from django.contrib import admin

from apps.core.admin import BaseAdmin, ReadOnlyAdmin

from .models import OneTimeToken, SocialIdentity, User


@admin.register(User)
class UserAdmin(BaseAdmin):
    list_display = ("email", "full_name", "role", "is_active", "is_staff", "email_verified_at", "join_date")
    list_filter = ("role", "is_active", "is_staff", "is_superuser")
    search_fields = ("email", "full_name", "phone")
    ordering = ("-join_date",)
    readonly_fields = ("last_login", "join_date", "created_at", "updated_at", "email_verified_at")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Profile", {"fields": ("full_name", "phone", "profile_image")}),
        ("Access", {"fields": ("role", "is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("email_verified_at", "last_login", "join_date", "created_at", "updated_at")}),
    )
    filter_horizontal = ("groups", "user_permissions")
    ACCESS_FIELDS = ("role", "is_staff", "is_superuser", "groups", "user_permissions", "is_active")

    def get_readonly_fields(self, request, obj=None):
        base = ("last_login", "join_date", "created_at", "updated_at", "email_verified_at")
        if request.user.is_superuser:
            return base
        # Only a Django superuser may change who can access the admin or what role a user holds.
        return base + self.ACCESS_FIELDS


@admin.register(SocialIdentity)
class SocialIdentityAdmin(ReadOnlyAdmin):
    list_display = ("user", "provider", "provider_uid", "email_at_link", "created_at")
    list_filter = ("provider",)
    search_fields = ("user__email", "provider_uid", "email_at_link")


@admin.register(OneTimeToken)
class OneTimeTokenAdmin(ReadOnlyAdmin):
    list_display = ("user", "purpose", "expires_at", "used_at", "created_at")
    list_filter = ("purpose",)
    search_fields = ("user__email",)
    exclude = ("token_hash",)

