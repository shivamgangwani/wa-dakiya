from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError

from messaging.demo import seed_demo


class Command(BaseCommand):
    help = "Seed synthetic offline fixtures without sending or queuing messages."

    def handle(self, *args, **options):
        try:
            seed_demo()
        except IntegrityError:
            raise CommandError("Demo fixture conflict. No changes committed.") from None
        self.stdout.write("Offline demo ready. No messages queued.")
