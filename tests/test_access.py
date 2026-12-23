import base64

import pytest
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction

from accounts.models import AuditEvent, BusinessSettings, RoleGrant, User
from accounts.services import change_timezone, grant_role, replace_credential
from connections.models import Credential

pytestmark = pytest.mark.django_db


@pytest.fixture
def operator():
    return User.objects.create_superuser(username="operator")


@pytest.fixture
def agent(operator):
    user = User.objects.create_user(username="operator2")
    grant_role(actor=operator, user=user, role="agent")
    return user


def test_agent_cannot_replace_credential(client, agent, operator, settings):
    settings.CREDENTIAL_KEY = "ab" * 32
    client.force_login(operator)
    url = "/dashboard/credentials/"
    secret = "synthetic-token"
    response = client.post(url, {"token": secret}, follow=True)
    assert response.status_code == 200
    assert secret.encode() not in response.content
    encrypted = bytes(Credential.objects.get().ciphertext)
    assert secret.encode() not in encrypted
    key = base64.urlsafe_b64encode(bytes.fromhex(settings.CREDENTIAL_KEY))
    assert Fernet(key).decrypt(encrypted) == secret.encode()
    event = AuditEvent.objects.get(action="credential.changed")
    assert event.actor == operator
    assert secret not in str(vars(event))
    client.force_login(agent)
    assert client.post(url, {"token": "replacement"}).status_code == 403
    with pytest.raises(PermissionDenied):
        replace_credential(actor=agent, token="replacement")
    assert bytes(Credential.objects.get().ciphertext) == encrypted
    assert AuditEvent.objects.filter(action="credential.changed").count() == 1


def test_missing_encryption_key_fails_closed(client, operator, settings):
    settings.CREDENTIAL_KEY = ""
    client.force_login(operator)
    response = client.post("/dashboard/credentials/", {"token": "synthetic-token"})
    assert response.status_code == 503
    assert b"synthetic-token" not in response.content
    assert not Credential.objects.exists()
    assert not AuditEvent.objects.exists()


def test_grants_combine_and_revoke(client, agent, operator):
    client.force_login(operator)
    data = {"user": agent.pk, "role": "administrator"}
    assert (
        client.post("/dashboard/roles/", data | {"operation": "grant"}).status_code
        == 302
    )
    assert RoleGrant.objects.filter(user=agent).count() == 2
    client.force_login(agent)
    url = "/dashboard/settings/"
    assert client.post(url, {"timezone": "Asia/Kolkata"}).status_code == 302
    assert BusinessSettings.objects.get().timezone == "Asia/Kolkata"
    event = AuditEvent.objects.get(action="timezone.changed")
    assert event.actor == agent
    assert (event.before, event.after) == ("UTC", "Asia/Kolkata")
    assert client.post(url, {"timezone": "../invalid"}).status_code == 400
    assert BusinessSettings.objects.get().timezone == "Asia/Kolkata"
    assert AuditEvent.objects.filter(action="timezone.changed").count() == 1
    client.force_login(operator)
    assert (
        client.post("/dashboard/roles/", data | {"operation": "revoke"}).status_code
        == 302
    )
    assert AuditEvent.objects.get(action="role.revoked").actor == operator
    client.force_login(agent)
    assert client.get("/dashboard/").status_code == 200
    assert client.get(url).status_code == 403
    assert client.post(url, {"timezone": "UTC"}).status_code == 403
    assert (
        client.post("/dashboard/roles/", data | {"operation": "grant"}).status_code
        == 403
    )
    with pytest.raises(PermissionDenied):
        grant_role(actor=agent, user=agent, role="administrator")


def test_database_grant_constraints(agent):
    for role in ["agent", "unknown"]:
        with pytest.raises(IntegrityError), transaction.atomic():
            RoleGrant.objects.create(user=agent, role=role)


def test_audit_failure_rolls_back_settings(operator, monkeypatch):
    def fail(**kwargs):
        raise IntegrityError

    change_timezone(actor=operator, timezone="Europe/London")
    monkeypatch.setattr(AuditEvent.objects, "create", fail)
    with pytest.raises(IntegrityError):
        change_timezone(actor=operator, timezone="UTC")
    assert BusinessSettings.objects.get().timezone == "Europe/London"


@pytest.mark.parametrize("role", ["manager", "developer"])
def test_non_admin_grants_cannot_manage_settings(role, client, operator):
    user = User.objects.create_user(username=role, is_staff=True)
    grant_role(actor=operator, user=user, role=role)
    client.force_login(user)
    assert client.get("/dashboard/").status_code == 200
    assert client.get("/dashboard/settings/").status_code == 403
    assert (
        client.post("/dashboard/credentials/", {"token": "synthetic"}).status_code
        == 403
    )
    assert not Credential.objects.exists()


def test_disabled_administrator_denied(operator):
    operator.is_active = False
    operator.save()
    with pytest.raises(PermissionDenied):
        change_timezone(actor=operator, timezone="Asia/Kolkata")
    assert not BusinessSettings.objects.exists()
