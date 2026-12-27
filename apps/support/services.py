import requests
from django.conf import settings

from apps.core.exceptions import BusinessError
from apps.notifications.services import queue_email
from apps.support.models import SupportRequest

TURNSTILE_VERIFY = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def verify_turnstile(token, remote_ip=None):
    """Cloudflare Turnstile check. Skipped when no secret is configured (local development)."""
    if not settings.TURNSTILE_SECRET_KEY:
        return
    if not token:
        raise BusinessError("Please complete the security check.", code="captcha_required")
    try:
        r = requests.post(TURNSTILE_VERIFY, data={"secret": settings.TURNSTILE_SECRET_KEY, "response": token,
                                                   "remoteip": remote_ip or ""}, timeout=10)
        ok = r.json().get("success") is True
    except (requests.RequestException, ValueError):
        ok = False
    if not ok:
        raise BusinessError("The security check failed.", code="captcha_failed")


def create_request(name, email, subject, message):
    """Save a contact message and tell the team. The record is kept even if the email fails."""
    req = SupportRequest.objects.create(
        subject=subject, category="contact_form", message=f"From: {name} <{email}>\n\n{message}",
    )
    queue_email(f"support:{req.id}:team", settings.TEAM_INBOX, f"Website enquiry: {subject}",
                "New contact message", [("From", f"{name} <{email}>"), ("Subject", subject), ("Message", message)])
    return req
