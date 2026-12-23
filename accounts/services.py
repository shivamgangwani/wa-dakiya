import base64
from zoneinfo import available_timezones

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import (
    ImproperlyConfigured,
    PermissionDenied,
    ValidationError,
)
from django.db import transaction

from connections.models import Credential

from .models import AuditEvent, BusinessSettings, Role, RoleGrant


def roles_for(actor):
    if not actor.is_authenticated or not actor.is_active:
        return set()
    roles = set(actor.grants.values_list("role", flat=True))
    if actor.is_superuser:
        roles.add(Role.ADMINISTRATOR)
    return roles


def require_admin(actor):
    if Role.ADMINISTRATOR not in roles_for(actor):
        raise PermissionDenied


@transaction.atomic
def grant_role(*, actor, user, role):
    require_admin(actor)
    if role not in Role.values:
        raise ValidationError("Unknown role.")
    _, created = RoleGrant.objects.get_or_create(user=user, role=role)
    if created:
        AuditEvent.objects.create(
            actor=actor, action="role.granted", target_user=user, after=role
        )


@transaction.atomic
def revoke_role(*, actor, user, role):
    require_admin(actor)
    removed, _ = RoleGrant.objects.filter(user=user, role=role).delete()
    if removed:
        AuditEvent.objects.create(
            actor=actor, action="role.revoked", target_user=user, before=role
        )


@transaction.atomic
def change_timezone(*, actor, timezone):
    require_admin(actor)
    if timezone not in available_timezones():
        raise ValidationError("Choose a valid IANA timezone.")
    business, _ = BusinessSettings.objects.select_for_update().get_or_create(pk=1)
    if business.timezone != timezone:
        before = business.timezone
        business.timezone = timezone
        business.save(update_fields=["timezone"])
        AuditEvent.objects.create(
            actor=actor, action="timezone.changed", before=before, after=timezone
        )


@transaction.atomic
def replace_credential(*, actor, token):
    require_admin(actor)
    if not token.strip():
        raise ValidationError("Enter a credential.")
    try:
        key = bytes.fromhex(settings.CREDENTIAL_KEY)
        cipher = Fernet(base64.urlsafe_b64encode(key))
    except ValueError:
        raise ImproperlyConfigured("Configure a 32-byte CREDENTIAL_KEY.") from None
    Credential.objects.update_or_create(
        pk=1, defaults={"ciphertext": cipher.encrypt(token.encode())}
    )
    AuditEvent.objects.create(actor=actor, action="credential.changed")
