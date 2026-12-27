from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.notifications import resend
from apps.notifications.models import EmailMessage
from apps.notifications.templating import layout, text_version

MAX_ATTEMPTS = 5
RETRY_MINUTES = [1, 5, 30, 120]


def queue_email(key, to, subject, title, rows, intro=None):
    """Queue one branded email. Safe to call twice with the same key: the second call is a no-op."""
    if not to:
        return None
    with transaction.atomic():
        message, _ = EmailMessage.objects.get_or_create(
            idempotency_key=key,
            defaults={
                "to": to,
                "subject": subject,
                "html": layout(title, rows, intro=intro),
                "text": text_version(title, rows, intro=intro),
            },
        )
    return message


def notify_parties(key, event, subject, message, facts, customer=None, partner=None,
                   partner_facts=None, partner_payout_hidden=True):
    """Email the customer and/or partner, and always send the team a structured copy.

    Rules:
    - Partner emails never include renter name, phone or email.
    - Partner payout is shown to the partner and the team only, never to the customer.
    """
    team_rows = [
        ("Event", event),
        ("Reference", key),
        ("Customer", customer and f"{customer.get('name', '')} <{customer.get('email', '')}> {customer.get('phone', '')}"),
        ("Partner", partner and f"{partner.get('name', '')} <{partner.get('email', '')}>"),
    ] + list(facts)
    if partner_facts:
        team_rows += [(f"Partner: {label}", value) for label, value in partner_facts]

    if customer and customer.get("email"):
        queue_email(f"{key}:customer", customer["email"], subject, subject, list(facts), intro=message)
    if partner and partner.get("email"):
        partner_rows = list(facts) + list(partner_facts or [])
        queue_email(f"{key}:partner", partner["email"], subject, subject, partner_rows, intro=message)
    queue_email(f"{key}:team", settings.TEAM_INBOX, f"[Team] {subject}", f"[Team] {subject}", team_rows)


def send_pending(batch_size=50, now=None):
    """Send queued emails. Returns (sent, failed) counts. Called every minute by a systemd timer."""
    now = now or timezone.now()
    sent = failed = 0
    due = list(
        EmailMessage.objects.filter(status="queued", next_attempt_at__lte=now)
        .order_by("created_at")[:batch_size]
    )
    for message in due:
        message.attempts += 1
        try:
            provider_id = resend.send(message.to, message.subject, message.html, message.text,
                                      message.idempotency_key)
        except Exception as exc:  # noqa: BLE001  any send failure is retried, never raised
            message.last_error = str(exc)[:1000]
            if message.attempts >= MAX_ATTEMPTS:
                message.status = "failed"
                failed += 1
            else:
                delay = RETRY_MINUTES[min(message.attempts - 1, len(RETRY_MINUTES) - 1)]
                message.next_attempt_at = now + timedelta(minutes=delay)
        else:
            message.status = "sent"
            message.provider_id = provider_id
            message.sent_at = now
            message.last_error = ""
            sent += 1
        message.save()
    return sent, failed
