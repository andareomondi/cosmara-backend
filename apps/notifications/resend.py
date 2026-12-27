import requests
from django.conf import settings

RESEND_URL = "https://api.resend.com/emails"


class EmailSendError(Exception):
    pass


def send(to, subject, html, text, idempotency_key):
    """Send one email through Resend. Returns the provider message id.

    The Idempotency-Key header means Resend also refuses duplicates if we retry after a timeout.
    """
    if not settings.RESEND_API_KEY:
        raise EmailSendError("RESEND_API_KEY is not set.")
    response = requests.post(
        RESEND_URL,
        headers={
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Idempotency-Key": idempotency_key[:256],
        },
        json={
            "from": settings.RESEND_FROM_EMAIL,
            "to": [to],
            "subject": subject,
            "html": html,
            "text": text or None,
        },
        timeout=15,
    )
    if response.status_code >= 300:
        raise EmailSendError(f"Resend returned {response.status_code}: {response.text[:300]}")
    return response.json().get("id", "")
