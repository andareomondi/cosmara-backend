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


@pytest.mark.django_db
def test_second_reset_request_inside_cooldown_sends_nothing(queued):
    User.objects.create_user("cool@example.com", "Sup3r-secret-pass", full_name="Cool",
                             email_verified_at=timezone.now())
    services.request_password_reset("cool@example.com")
    services.request_password_reset("cool@example.com")
    assert len(queued) == 1


@pytest.mark.django_db
def test_reset_allowed_again_after_cooldown(queued):
    from datetime import timedelta

    from apps.accounts.models import OneTimeToken

    user = User.objects.create_user("later@example.com", "Sup3r-secret-pass", full_name="Later",
                                    email_verified_at=timezone.now())
    services.request_password_reset("later@example.com")
    OneTimeToken.objects.filter(user=user).update(created_at=timezone.now() - timedelta(seconds=61))
    services.request_password_reset("later@example.com")
    assert len(queued) == 2
