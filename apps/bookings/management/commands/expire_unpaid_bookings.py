from django.core.management.base import BaseCommand

from apps.bookings.services import expire_unpaid_bookings


class Command(BaseCommand):
    help = "Mark bookings that were never paid as failed. Run every 5 minutes."

    def handle(self, *args, **options):
        self.stdout.write(f"expired={expire_unpaid_bookings()}")
