import pytest

from apps.notifications import resend, services
from apps.notifications.models import EmailMessage


@pytest.mark.django_db(transaction=True)
def test_queued_email_is_sent_on_commit(monkeypatch):
    monkeypatch.setattr(resend, "send", lambda *a, **k: "provider-123")
    services.queue_email("immediate:ok", "guest@example.com", "Hi", "Hi", [("A", "B")])
    msg = EmailMessage.objects.get(idempotency_key="immediate:ok")
    assert msg.status == "sent"
    assert msg.provider_id == "provider-123"


@pytest.mark.django_db(transaction=True)
def test_failed_immediate_send_stays_queued_for_retry(monkeypatch):
    def boom(*a, **k):
        raise resend.EmailSendError("Resend returned 500")
    monkeypatch.setattr(resend, "send", boom)
    services.queue_email("immediate:fail", "guest@example.com", "Hi", "Hi", [("A", "B")])
    msg = EmailMessage.objects.get(idempotency_key="immediate:fail")
    assert msg.status == "queued"
    assert msg.attempts == 1
    assert "500" in msg.last_error
