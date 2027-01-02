import pytest
from django.utils import timezone

from apps.accounts import services
from apps.accounts.models import User


@pytest.fixture
def queued(monkeypatch):
    sent = []
    monkeypatch.setattr(services, "queue_email", lambda *args, **kwargs: sent.append(args))
    return sent


@pytest.mark.django_db
def test_reset_email_goes_to_verified_account(queued):
    User.objects.create_user("verified@example.com", "Sup3r-secret-pass", full_name="Verified",
                             email_verified_at=timezone.now())
    services.request_password_reset("verified@example.com")
    assert len(queued) == 1


@pytest.mark.django_db
def test_no_reset_email_for_unverified_account(queued):
    User.objects.create_user("unverified@example.com", "Sup3r-secret-pass", full_name="Unverified")
    services.request_password_reset("unverified@example.com")
    assert queued == []


@pytest.mark.django_db
def test_no_reset_email_for_unknown_address(queued):
    services.request_password_reset("nobody@example.com")
    assert queued == []
