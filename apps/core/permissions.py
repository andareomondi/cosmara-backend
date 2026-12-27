from rest_framework.permissions import BasePermission

STAFF_ROLES = ("facilitator", "super_admin")
SUPER_ADMIN_ROLES = ("super_admin",)


def has_role(user, roles):
    return bool(user and user.is_authenticated and user.role in roles)


class IsStaff(BasePermission):
    """Facilitators and super admins."""

    def has_permission(self, request, view):
        return has_role(request.user, STAFF_ROLES)


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, SUPER_ADMIN_ROLES)


class IsPartner(BasePermission):
    """A signed-in user with an approved partner application or at least one car of their own."""

    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        return user.cars.exists() or user.partner_applications.filter(status="approved").exists()
