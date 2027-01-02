import pytest
from django.apps import apps
from django.contrib import admin
from django.urls import reverse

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
