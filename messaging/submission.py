import hashlib
import json
import re
from datetime import timedelta
from typing import Literal

from django.db import transaction
from django.utils import timezone
from ninja import Schema
from pydantic import AwareDatetime, ConfigDict, Field, StrictInt, field_validator

from connections.models import PhoneNumber
from contacts.models import ConsentRecord, Contact
from developers.models import APIKey, Application, IdempotencyRecord
from developers.services import APIError
from templates.models import TemplateVersion

from .models import Message, Status

ROUTE = "/api/v1/messages"


class Submission(Schema):
    model_config = ConfigDict(extra="forbid")
    sender: str | None = Field(default=None, min_length=1, max_length=64)
    to: str = Field(pattern=r"^\+[1-9][0-9]{1,14}$")
    template: str = Field(min_length=1, max_length=128)
    language: str = Field(min_length=1, max_length=32)
    parameters: dict[str, str] = Field(default_factory=dict)
    priority: Literal["normal", "urgent"] = "normal"
    expires_in: StrictInt | None = Field(default=None, gt=0, le=2147483647)
    scheduled_at: AwareDatetime | None = None

    @field_validator("scheduled_at", mode="before")
    @classmethod
    def utc_only(cls, value):
        if value is not None and (
            not isinstance(value, str) or not value.endswith(("Z", "+00:00"))
        ):
            raise ValueError("UTC timestamp required")
        return value


def check_consent(contact, purpose, now):
    # An unverified grant cannot undo a withdrawal. Global permission alone
    # never supplies the missing purpose-specific grant.
    allowed = {"global": True, purpose: False}
    records = (
        ConsentRecord.objects.filter(
            contact=contact, purpose__in=allowed, effective_at__lte=now
        )
        .order_by("effective_at", "pk")
        .values_list("purpose", "granted", "verified")
    )
    withdrawn = set()
    for scope, granted, verified in records:
        if not granted:
            withdrawn.add(scope)
        elif scope in withdrawn and not verified:
            continue
        allowed[scope] = granted
    if not all(allowed.values()):
        raise APIError(403, "consent_required", "Effective consent is required.")


def resolve_template(sender, data):
    versions = TemplateVersion.objects.filter(
        account=sender.account, name=data.template, locale=data.language
    ).order_by("-revision")
    template = versions.first()
    if (
        not template
        or template.status != "approved"
        or not template.available
        or versions.exclude(provider_id=template.provider_id).exists()
    ):
        raise APIError(
            422, "template_unavailable", "Choose an available approved template."
        )
    names = set(
        re.findall(r"{{\s*([A-Za-z0-9_]+)\s*}}", json.dumps(template.components))
    )
    if names != data.parameters.keys() or any(
        not value.strip() for value in data.parameters.values()
    ):
        raise APIError(
            422, "invalid_parameters", "Supply all and only the template variables."
        )
    return template


def _enqueue(data):
    senders = PhoneNumber.objects.select_related("account").filter(account__mode="mock")
    if data.sender is not None:
        senders = senders.filter(public_id=data.sender)
    try:
        sender = senders.get()
    except PhoneNumber.DoesNotExist:
        raise APIError(404, "sender_not_found", "Sender not found.") from None
    except PhoneNumber.MultipleObjectsReturned:
        raise APIError(422, "sender_required", "Specify a sender.") from None
    template = resolve_template(sender, data)
    contact = Contact.objects.select_for_update().filter(phone=data.to).first()
    if not contact:
        raise APIError(403, "consent_required", "Effective consent is required.")
    now = timezone.now()
    check_consent(contact, template.category, now)
    expiry = now + timedelta(seconds=data.expires_in) if data.expires_in else None
    if expiry and data.scheduled_at and data.scheduled_at >= expiry:
        raise APIError(422, "invalid_schedule", "Schedule before expiry.")
    scheduled = data.scheduled_at and data.scheduled_at > now
    return Message.objects.create(
        sender=sender,
        contact=contact,
        template=template,
        parameters=data.parameters,
        priority=data.priority,
        scheduled_at=data.scheduled_at,
        expires_at=expiry,
        status=Status.SCHEDULED if scheduled else Status.QUEUED,
    )


@transaction.atomic
def submit(*, credential, key, data):
    # Serialize first submissions and rotation for this app, including keys
    # with no existing idempotency row to lock.
    app = Application.objects.select_for_update().get(pk=credential.application_id)
    active = APIKey.objects.filter(
        pk=credential.pk, application=app, revoked_at=None
    ).first()
    if not active:
        raise APIError(401, "invalid_credentials", "Invalid API key.")
    required = {"messages:send"}
    if data.priority == "urgent":
        required.add("messages:urgent")
    if not required.issubset(active.scopes):
        raise APIError(403, "insufficient_scope", "Required scope missing.")
    if not re.fullmatch(r"[!-~]{1,128}", key):
        raise APIError(422, "invalid_key", "Supply a valid Idempotency-Key.")
    canonical = json.dumps(
        data.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    )
    if r"\u0000" in canonical:
        raise APIError(422, "invalid_payload", "Invalid character.")
    fingerprint = hashlib.sha256(canonical.encode()).hexdigest()
    previous = IdempotencyRecord.objects.filter(application=app, key=key).first()
    if previous:
        if previous.route != ROUTE or previous.payload_hash != fingerprint:
            raise APIError(
                409, "idempotency_conflict", "Key already used for a different request."
            )
        return previous.receipt

    message = _enqueue(data)
    receipt = {
        "id": str(message.pk),
        "status": message.status,
        "created_at": message.created_at.isoformat(),
        "scheduled_at": message.scheduled_at.isoformat()
        if message.scheduled_at
        else None,
    }
    IdempotencyRecord.objects.create(
        application=app,
        key=key,
        route=ROUTE,
        payload_hash=fingerprint,
        message=message,
        receipt=receipt,
    )
    return receipt
