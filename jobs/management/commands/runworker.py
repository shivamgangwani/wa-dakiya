import signal
from threading import Event

from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Run the idle worker until SIGTERM or SIGINT."

    def handle(self, *args, **options):
        stopped = Event()

        def stop(signum, frame):
            stopped.set()

        previous = {
            sig: signal.signal(sig, stop) for sig in (signal.SIGTERM, signal.SIGINT)
        }
        try:
            self.stdout.write("Worker idle.")
            self.stdout.flush()
            stopped.wait()
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
