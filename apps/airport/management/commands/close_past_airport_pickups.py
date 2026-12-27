from django.core.management.base import BaseCommand

from apps.airport import services


class Command(BaseCommand):
    help = "Close or expire airport pickups whose arrival has passed."

    def handle(self, *args, **options):
        changed = services.close_past_pickups()
        self.stdout.write(f"Updated {changed} pickup(s)")
