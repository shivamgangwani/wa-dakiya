from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from messaging.delivery import RECEIPTS, simulate_receipt


class Command(BaseCommand):
    help = "Record a synthetic receipt for an accepted mock message."

    def add_arguments(self, parser):
        parser.add_argument("message_id", type=UUID)
        parser.add_argument("status", choices=RECEIPTS)

    def handle(self, *args, **options):
        try:
            simulate_receipt(options["message_id"], options["status"])
        except ValueError as error:
            raise CommandError(str(error)) from None
