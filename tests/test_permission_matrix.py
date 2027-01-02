"""Every endpoint, every role: the view must refuse the roles it does not allow.

The expectations below are the written policy. They come from this file, not
from the views, so a view that declares the wrong permission class fails.
Any new staff-level view must be classified here, or the test fails.
"""

import re
import uuid

import pytest
from django.urls import get_resolver
from rest_framework.permissions import AllowAny
from rest_framework.test import APIClient
from rest_framework.views import APIView

from apps.core.permissions import IsPartner, IsStaff, IsSuperAdmin

# Super admin only: facilitators must be refused.
SUPER_ADMIN_VIEWS = {
    "StaffPickupRateListCreateView", "StaffRateListCreateView", "StaffRateDetailView",
    "StaffAdminBookingCreateView", "StaffCarListCreateView", "StaffCarDetailView",
    "StaffCarAvailabilityView", "StaffGalleryListCreateView", "StaffGalleryDetailView",
    "StaffApplicationListView", "StaffApplicationApproveView", "StaffApplicationRejectView",
    "StaffReviewModerateView", "StaffPendingReviewsView", "StaffSettingsView",
    "StaffTourListCreateView", "StaffTourDetailView", "StaffTourRequestListView",
    "StaffTourDetailsView", "StaffTourStatusView", "StaffUserListView", "UserRoleView",
    "StaffWeddingListView", "StaffWeddingDetailView", "StaffWeddingCloseView",
    "StaffWeddingContactedView", "StaffWeddingNotesView", "StaffWeddingQuoteView",
    "StaffSupportListView",
}

# Facilitators and super admins.
FACILITATOR_VIEWS = {
    "StaffPickupListView", "StaffPickupStatusView", "StaffBookingListView", "StaffBookingDetailView",
    "StaffReturnFeeQuoteView", "StaffProcessReturnView", "StaffChargeReturnFeeView",
    "StaffBookingStatusView", "StaffOrderListView", "StaffOrderReturnView", "StaffOrderStepView",
    "StaffProductListCreateView", "StaffProductDetailView",
    "StaffConfirmUploadView", "StaffDeleteUploadsView", "StaffPresignView",
}

HTTP = ("get", "post", "put", "patch", "delete")
SWAGGER = {"SpectacularSwaggerView", "SpectacularRedocView", "SpectacularAPIView"}


def _fill(path):
    path = re.sub(r"<uuid:\w+>", str(uuid.uuid4()), path)
    path = re.sub(r"<int:\w+>", "1", path)
    path = re.sub(r"<(str|slug):\w+>", "sample", path)
    return "/" + path


def _endpoints():
    found = []

    def walk(patterns, prefix=""):
        for p in patterns:
            if hasattr(p, "url_patterns"):
                walk(p.url_patterns, prefix + str(p.pattern))
                continue
            cls = getattr(p.callback, "cls", None) or getattr(p.callback, "view_class", None)
            if cls is None or not issubclass(cls, APIView):
                continue
            found.append((_fill(prefix + str(p.pattern)), cls))

    walk(get_resolver().url_patterns)
    return found


ENDPOINTS = _endpoints()


def _is_staff_level(cls):
    return any(p is IsStaff or p is IsSuperAdmin for p in cls.permission_classes)


def test_every_staff_view_is_classified():
    staff_views = {cls.__name__ for _, cls in ENDPOINTS if _is_staff_level(cls) and cls.__name__ not in SWAGGER}
    unclassified = staff_views - SUPER_ADMIN_VIEWS - FACILITATOR_VIEWS
    assert unclassified == set(), f"add these to the policy in test_permission_matrix.py: {sorted(unclassified)}"


def test_classified_views_match_their_declared_permissions():
    for _path, cls in ENDPOINTS:
        if cls.__name__ in SUPER_ADMIN_VIEWS:
            assert any(p is IsSuperAdmin for p in cls.permission_classes), cls.__name__
        if cls.__name__ in FACILITATOR_VIEWS:
            assert any(p is IsStaff for p in cls.permission_classes), cls.__name__


def test_every_app_view_declares_its_own_permissions():
    undeclared = []
    for _, cls in ENDPOINTS:
        if not cls.__module__.startswith("apps.") or cls.__name__ in SWAGGER:
            continue
        if not any("permission_classes" in k.__dict__ for k in cls.__mro__ if k.__module__.startswith("apps.")):
            undeclared.append(f"{cls.__module__}.{cls.__name__}")
    assert undeclared == [], f"views relying on the global default: {undeclared}"


@pytest.mark.django_db
@pytest.mark.parametrize("path,cls", ENDPOINTS, ids=[p for p, _ in ENDPOINTS])
def test_roles_are_refused_where_policy_says(path, cls, make_user):
    if cls.__name__ in SWAGGER:
        pytest.skip("API docs: governed by API_DOCS_PUBLIC")
    if any(p is AllowAny for p in cls.permission_classes) or any(p is IsPartner for p in cls.permission_classes):
        pytest.skip("public or partner-scoped; covered by its own tests")

    methods = [m for m in HTTP if hasattr(cls, m)]
    customer = make_user("matrix-customer@example.com")
    facilitator = make_user("matrix-facilitator@example.com", role="facilitator", is_staff=True)
    client = APIClient()

    # Anonymous: refused everywhere it is not public.
    for method in methods:
        response = getattr(client, method)(path, format="json")
        assert response.status_code in (401, 403), (method, path, response.status_code)

    if cls.__name__ in SUPER_ADMIN_VIEWS | FACILITATOR_VIEWS:
        # Customer: refused by every staff-level view.
        client.force_authenticate(user=customer)
        for method in methods:
            response = getattr(client, method)(path, format="json")
            assert response.status_code == 403, (method, path, response.status_code)
        client.force_authenticate(user=None)

    if cls.__name__ in SUPER_ADMIN_VIEWS:
        # Facilitator: refused by super-admin-only views.
        client.force_authenticate(user=facilitator)
        for method in methods:
            response = getattr(client, method)(path, format="json")
            assert response.status_code == 403, (method, path, response.status_code)
        client.force_authenticate(user=None)

    if cls.__name__ in FACILITATOR_VIEWS and "get" in methods:
        # Facilitator: allowed through (GET only, so the probe never writes).
        client.force_authenticate(user=facilitator)
        response = client.get(path, format="json")
        assert response.status_code not in (401, 403), (path, response.status_code)
        client.force_authenticate(user=None)
