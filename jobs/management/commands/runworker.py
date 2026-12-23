import signal
from threading import Event

from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, connections

from messaging.delivery import SCENARIOS, process_next


class Command(BaseCommand):
    help = "Process due mock messages until SIGTERM or SIGINT."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once", action="store_true", help="Process at most one due message."
        )
        parser.add_argument("--scenario", choices=SCENARIOS, default="success")

    def handle(self, *args, **options):
        if options["once"]:
            process_next(options["scenario"])
            return
        if options["scenario"] != "success":
            raise CommandError("Use --once for special mock scenarios.")

        stopped = Event()

        def stop(signum, frame):
            stopped.set()

        previous = {
            sig: signal.signal(sig, stop) for sig in (signal.SIGTERM, signal.SIGINT)
        }
        try:
            while not stopped.is_set():
                try:
                    if not process_next():
                        stopped.wait(0.5)
                except OperationalError:
                    connections.close_all()
                    self.stderr.write("Database unavailable. Retrying.")
                    stopped.wait(2)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
