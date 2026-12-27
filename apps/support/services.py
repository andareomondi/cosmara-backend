from django.conf import settings
from django.db import transaction

from apps.notifications.services import queue_email
from apps.support.models import SupportRequest


def create_support_request(subject="", category="", message="", contact_name="", contact_email="",
                           contact_phone=""):
    with transaction.atomic():
        req = SupportRequest.objects.create(
            subject=subject, category=category, message=message, contact_name=contact_name,
            contact_email=contact_email, contact_phone=contact_phone,
        )
        rows = [("Subject", subject), ("Category", category), ("Name", contact_name),
                ("Email", contact_email), ("Phone", contact_phone), ("Message", message)]
        queue_email(f"support:{req.id}:team", settings.TEAM_INBOX, f"[Support] {subject or category or 'Message'}",
                    "New support request", rows)
        if contact_email:
            queue_email(f"support:{req.id}:customer", contact_email, "We received your message",
                        "Thanks for getting in touch", [("Subject", subject)],
                        intro="Our team has your message and will reply soon.")
    return req
