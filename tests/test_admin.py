import pytest
from django.apps import apps
from django.contrib import admin
from django.urls import reverse

from apps.accounts.models import User
from apps.core.models import AuditEvent


def _app_models():
    return [m for m in apps.get_models() if m._meta.app_label in
            {c.label for c in apps.get_app_configs() if c.name.startswith("apps.")}]


def test_every_app_model_is_registered_in_admin():
    missing = [m._meta.label for m in _app_models() if m not in admin.site._registry]
    assert missing == [], f"models not registered in admin: {missing}"


@pytest.mark.django_db
def test_every_registered_changelist_loads_for_superuser(client, make_user):
    superuser = make_user("root@example.com", role="super_admin", is_staff=True)
    superuser.is_superuser = True
    superuser.save()
    client.force_login(superuser)
    failures = []
    for model in _app_models():
        if model not in admin.site._registry:
            continue
        url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")
        response = client.get(url)
        if response.status_code != 200:
            failures.append((model._meta.label, response.status_code))
    assert failures == []


@pytest.mark.django_db
def test_audit_events_are_append_only():
    event = AuditEvent.objects.create(action="test.created", entity_type="booking", entity_id="1")
    event.action = "changed"
    with pytest.raises(RuntimeError):
        event.save()
    with pytest.raises(RuntimeError):
        event.delete()


@pytest.mark.django_db
def test_audit_events_are_read_only_in_admin(client, make_user):
    superuser = make_user("root@example.com", role="super_admin", is_staff=True)
    superuser.is_superuser = True
    superuser.save()
    event = AuditEvent.objects.create(action="test.created", entity_type="booking", entity_id="1")
    client.force_login(superuser)
    assert client.get(reverse("admin:core_auditevent_changelist")).status_code == 200
    assert client.post(reverse("admin:core_auditevent_delete", args=[event.pk]), {"post": "yes"}).status_code == 403
    assert AuditEvent.objects.filter(pk=event.pk).exists()


@pytest.mark.django_db
def test_car_availability_change_is_audited(api, make_user, make_car):
    staff = make_user("root2@example.com", role="super_admin", is_staff=True)
    car = make_car()
    api.force_authenticate(user=staff)
    response = api.patch(f"/api/v1/staff/cars/{car.pk}/availability/", {"available": False}, format="json")
    assert response.status_code == 200, response.content
    event = AuditEvent.objects.get(action="car.availability_changed")
    assert event.actor == staff
    assert event.entity_id == str(car.pk)
    assert event.metadata == {"available": False}


@pytest.mark.django_db
@pytest.mark.parametrize("role,is_staff,expected", [
    ("customer", True, 302),        # staff flag alone grants nothing
    ("facilitator", True, 302),     # facilitators do not get the admin
    ("super_admin", False, 200),    # the role is what counts
])
def test_admin_access_follows_role(client, make_user, role, is_staff, expected):
    user = make_user(f"{role}{is_staff}@example.com", role=role, is_staff=is_staff)
    client.force_login(user)
    assert client.get(reverse("admin:index")).status_code == expected


@pytest.mark.django_db
def test_non_superuser_admin_cannot_change_roles(make_user):
    from django.contrib import admin as django_admin
    from django.test import RequestFactory

    from apps.accounts.admin import UserAdmin

    admin_user = make_user("sa@example.com", role="super_admin", is_staff=True)
    request = RequestFactory().get("/")
    request.user = admin_user
    readonly = UserAdmin(User, django_admin.site).get_readonly_fields(request)
    assert "role" in readonly and "is_superuser" in readonly and "is_staff" in readonly
