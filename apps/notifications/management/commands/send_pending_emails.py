from django.core.management.base import BaseCommand

from apps.notifications.services import send_pending


class Command(BaseCommand):
    help = "Send queued emails from the outbox. Run every minute."

    def handle(self, *args, **options):
        sent, failed = send_pending()
        self.stdout.write(f"sent={sent} failed={failed}")
