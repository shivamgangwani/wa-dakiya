from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_slug

from developers.services import SCOPES, issue_key


class Command(BaseCommand):
    help = "Issue a bearer token to stdout once. Capture it privately."

    def add_arguments(self, parser):
        parser.add_argument("application")
        parser.add_argument("--scope", action="append", choices=SCOPES, required=True)
        parser.add_argument(
            "--rotate",
            action="store_true",
            help="Revoke all previous keys for this application.",
        )

    def handle(self, *args, **options):
        name = options["application"]
        try:
            validate_slug(name)
        except ValidationError:
            raise CommandError("Use an application slug.") from None
        if len(name) > 100:
            raise CommandError("Application name exceeds 100 characters.")
        return issue_key(name, options["scope"], options["rotate"])
