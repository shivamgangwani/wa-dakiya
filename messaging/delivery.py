"""Local simulation only. No provider client, credentials or network operations."""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from developers.services import APIError, require_scopes

from .models import Message, MessageAttempt, Status
from .submission import check_consent, resolve_template

SCENARIOS = {
    "success": (Status.SENT, Status.DELIVERED),
    "rejection": (),
    "duplicate": (Status.SENT, Status.DELIVERED, Status.DELIVERED),
    "reversed": (Status.DELIVERED, Status.SENT),
}
RECEIPTS = (Status.SENT, Status.DELIVERED, Status.READ, Status.FAILED)
# A failure takes precedence over sent, but cannot undo proof of delivery.
PROGRESS = (Status.ACCEPTED, Status.SENT, Status.FAILED, Status.DELIVERED, Status.READ)


def _transition(message, status, reason=""):
    message.history.create(event_key=f"local:{status}", status=status, reason=reason)
    message.status = status
    message.save(update_fields=["status"])


def _receipt(message, status):
    # Each mock provider message emits at most one distinct signal of each kind.
    _, created = message.history.get_or_create(
        event_key=f"{message.provider_id}:{status}",
        defaults={
            "status": status,
            "reason": "mock_failed" if status == Status.FAILED else "",
        },
    )
    if created and PROGRESS.index(status) > PROGRESS.index(message.status):
        message.status = status
        message.save(update_fields=["status"])


@transaction.atomic
def simulate_receipt(message_id, status):
    if status not in RECEIPTS:
        raise ValueError("Unsupported receipt.")
    message = (
        Message.objects.select_for_update()
        .filter(
            pk=message_id,
            sender__account__mode="mock",
            provider_id__startswith="mock_",
            status__in=PROGRESS,
        )
        .first()
    )
    if not message:
        raise ValueError("No accepted mock message found.")
    _receipt(message, status)


@transaction.atomic
def process_next(scenario="success"):
    receipts = SCENARIOS[scenario]
    now = timezone.now()
    message = (
        Message.objects.select_for_update(skip_locked=True, of=("self",))
        .select_related("sender__account", "template", "contact")
        .filter(
            status__in=[Status.QUEUED, Status.SCHEDULED], sender__account__mode="mock"
        )
        .filter(
            Q(scheduled_at__isnull=True)
            | Q(scheduled_at__lte=now)
            | Q(expires_at__lte=now)
        )
        .order_by("created_at", "pk")
        .first()
    )
    if message is None:
        return False
    if message.expires_at and message.expires_at <= now:
        _transition(message, Status.EXPIRED)
        return True
    try:
        check_consent(message.contact, message.template.category, now)
        current = resolve_template(
            message.sender,
            message.template.name,
            message.template.locale,
            message.parameters,
        )
    except APIError as error:
        _transition(message, Status.SUPPRESSED, error.code)
        return True
    if current.pk != message.template_id:
        _transition(message, Status.SUPPRESSED, "template_changed")
        return True

    _transition(message, Status.PROCESSING)
    MessageAttempt.objects.create(
        message=message,
        number=1,
        outcome=Status.FAILED if scenario == "rejection" else Status.ACCEPTED,
    )
    if scenario == "rejection":
        _transition(message, Status.FAILED, "mock_rejected")
        return True
    message.provider_id = f"mock_{message.pk.hex}"
    message.save(update_fields=["provider_id"])
    _transition(message, Status.ACCEPTED)
    for status in receipts:
        _receipt(message, status)
    return True


@transaction.atomic
def lookup_status(credential, message_id):
    require_scopes(credential, {"messages:read"})
    message = (
        Message.objects.select_for_update(of=("self",))
        .filter(
            pk=message_id, idempotencyrecord__application_id=credential.application_id
        )
        .first()
    )
    if not message:
        raise APIError(404, "message_not_found", "Message not found.")
    history = list(message.history.values("status", "recorded_at", "reason"))
    statuses = {event["status"] for event in history}
    return {
        "id": str(message.pk),
        "status": message.status,
        "created_at": message.created_at,
        "scheduled_at": message.scheduled_at,
        "contradictory": Status.FAILED in statuses
        and bool(statuses & {Status.DELIVERED, Status.READ}),
        "history": history,
    }
