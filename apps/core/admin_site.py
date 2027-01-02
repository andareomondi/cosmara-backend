from django.contrib import admin

from apps.core.permissions import has_role


class CosmaraAdminSite(admin.AdminSite):
    """The Django admin is for super admins only.

    Access follows the application role (User.role), not the is_staff flag, so
    role changes made through the API take effect in the admin straight away.
    """

    site_header = "Cosmara administration"
    site_title = "Cosmara admin"

    def has_permission(self, request):
        return bool(request.user.is_active and has_role(request.user, ("super_admin",)))
