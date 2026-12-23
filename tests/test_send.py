from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import StringIO
from threading import Barrier

import pytest
from django.core.management import call_command
from django.db import connections
from django.test import Client

from contacts.models import ConsentRecord, Contact
from developers.models import APIKey, Application, IdempotencyRecord
from messaging.models import Message
from templates.models import TemplateVersion

pytestmark = pytest.mark.django_db
BODY = {
    "sender": "num_demo",
    "to": "+12025550123",
    "template": "order_dispatched",
    "language": "en",
    "parameters": {"reference": "1234"},
}


def issue(app="demo", *options):
    output = StringIO()
    call_command(
        "issue_api_key", app, "--scope", "messages:send", *options, stdout=output
    )
    return output.getvalue().strip()


@pytest.fixture
def token():
    call_command("seed_demo")
    return issue()


def post(token, body=BODY, key="dispatch-1234"):
    return Client().post(
        "/api/v1/messages",
        body,
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {token}",
        HTTP_IDEMPOTENCY_KEY=key,
    )


@pytest.mark.django_db(transaction=True)
def test_concurrent_submissions(token):
    barrier = Barrier(4)

    def submit(i):
        try:
            barrier.wait(timeout=10)
            body = dict(reversed(BODY.items())) if i % 2 else BODY
            response = post(token, body)
            assert response.status_code == 202
            return response.json()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(pool.map(submit, range(4)))
    assert receipts == [receipts[0]] * 4
    assert str(Message.objects.get().pk) == receipts[0]["id"]
    assert IdempotencyRecord.objects.count() == 1


def test_replay_rotation_conflict_and_application_boundary(token):
    assert token and token not in str(vars(APIKey.objects.get()))
    first = post(token)
    assert first.status_code == 202
    Message.objects.update(status="sent")
    rotated = issue("demo", "--rotate")
    assert post(token).status_code == 401
    assert post(rotated, BODY | {"priority": "normal"}).json() == first.json()
    assert (
        post(rotated, BODY | {"parameters": {"reference": "other"}}).status_code == 409
    )
    assert Message.objects.count() == 1
    assert post(issue("other")).status_code == 202
    assert Message.objects.count() == 2


def test_access_and_validation(token):
    assert post("invalid").status_code == 401
    assert post(token, key="").status_code == 422
    assert post(token, BODY | {"priority": "urgent"}).status_code == 403
    APIKey.objects.update(scopes=[])
    assert post(token).status_code == 403
    assert not Message.objects.exists()
    assert not IdempotencyRecord.objects.exists()


def test_consent_required(token):
    other = Contact.objects.create(phone="+12025550124")
    response = post(token, BODY | {"to": other.phone})
    assert response.status_code == 403
    assert response.json()["code"] == "consent_required"
    contact = Contact.objects.get(phone=BODY["to"])
    for purpose in ["utility", "global"]:
        ConsentRecord.objects.create(
            contact=contact,
            purpose=purpose,
            granted=False,
            source="test",
            evidence="withdrawal",
        )
        assert post(token).status_code == 403
        ConsentRecord.objects.create(
            contact=contact,
            purpose=purpose,
            granted=True,
            source="test",
            evidence="unverified",
        )
        assert post(token).status_code == 403
        ConsentRecord.objects.create(
            contact=contact,
            purpose=purpose,
            granted=True,
            source="test",
            evidence="verified",
            verified=True,
        )
    assert not IdempotencyRecord.objects.exists()
    assert not Message.objects.exists()
    assert post(token).status_code == 202


def test_template_validation_and_redaction(token):
    response = post(token, BODY | {"parameters": {"wrong": "synthetic-secret"}})
    assert response.status_code == 422
    assert b"synthetic-secret" not in response.content
    assert response.json()["request_id"] == response["X-Request-ID"]
    TemplateVersion.objects.update(available=False)
    assert post(token).status_code == 422
    assert not Message.objects.exists()


def test_scheduled_receipt(token, monkeypatch):
    now = datetime(2035, 1, 1, tzinfo=UTC)
    monkeypatch.setattr("django.utils.timezone.now", lambda: now)
    later = now + timedelta(hours=1)
    result = post(token, BODY | {"scheduled_at": later.isoformat(), "expires_in": 7200})
    assert result.status_code == 202
    assert result.json()["status"] == "scheduled"
    message = Message.objects.get()
    assert message.expires_at == now + timedelta(hours=2)
    assert message.scheduled_at == later


def test_application_limit(token):
    Application.objects.update(requests_per_minute=1)
    assert post(token).status_code == 202
    response = post(issue())
    assert response.status_code == 429
    assert int(response["Retry-After"]) > 0


def test_receipt_failure_rolls_back_message(token, monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("receipt write failed")

    monkeypatch.setattr(IdempotencyRecord.objects, "create", fail)
    with pytest.raises(RuntimeError, match="receipt write failed"):
        post(token)
    assert not Message.objects.exists()
    assert not IdempotencyRecord.objects.exists()


def test_invalid_payload_and_urgent_scope(token):
    invalid = post(token, BODY | {"to": "private-value"})
    assert invalid.status_code == 422
    assert "to" in invalid.json()["field_errors"]
    assert b"private-value" not in invalid.content
    assert post(token, BODY | {"unknown": True}).status_code == 422
    urgent = issue("demo", "--scope", "messages:urgent")
    assert post(urgent, BODY | {"priority": "urgent"}).status_code == 202
    assert Message.objects.get().priority == "urgent"


def lookup(token, receipt):
    return Client().get(
        f"/api/v1/messages/{receipt['id']}", HTTP_AUTHORIZATION=f"Bearer {token}"
    )


@pytest.mark.parametrize(
    ("scenario", "tail", "final"),
    [
        ("success", ["accepted", "sent", "delivered"], "delivered"),
        ("rejection", ["failed"], "failed"),
        ("duplicate", ["accepted", "sent", "delivered"], "delivered"),
        ("reversed", ["accepted", "delivered", "sent"], "delivered"),
    ],
)
def test_mock_history(token, scenario, tail, final):
    reader = issue("demo", "--scope", "messages:read")
    receipt = post(token).json()
    assert post(token).json() == receipt
    assert lookup(reader, receipt).json()["status"] == "queued"
    call_command("runworker", "--once", "--scenario", scenario)
    call_command("runworker", "--once")
    assert post(token).json() == receipt
    response = lookup(reader, receipt)
    assert response.status_code == 200
    assert b"reference" not in response.content and b"+1202" not in response.content
    result = response.json()
    assert result["status"] == final
    assert [e["status"] for e in result["history"]] == ["queued", "processing", *tail]
    message = Message.objects.get()
    assert message.attempts.count() == 1
    if final == "failed":
        assert not message.provider_id
        assert result["history"][-1]["reason"] == "mock_rejected"
    else:
        assert message.provider_id.startswith("mock_")


def test_status_is_scoped_to_owner(token):
    receipt = post(token).json()
    assert lookup("invalid", receipt).status_code == 401
    assert lookup(token, receipt).status_code == 403
    assert (
        lookup(issue("other", "--scope", "messages:read"), receipt).status_code == 404
    )


def test_late_receipts_and_contradiction(token):
    receipt = post(token).json()
    call_command("runworker", "--once")
    for status in ["read", "failed", "sent", "failed"]:
        call_command("simulate_receipt", receipt["id"], status)
    result = lookup(issue("demo", "--scope", "messages:read"), receipt).json()
    assert result["status"] == "read"
    assert result["contradictory"]
    assert [e["status"] for e in result["history"]][-3:] == [
        "delivered",
        "read",
        "failed",
    ]


@pytest.mark.parametrize("change", ["consent", "template", "expiry"])
def test_worker_rechecks_before_attempt(token, change, monkeypatch):
    now = datetime(2035, 1, 1, tzinfo=UTC)
    monkeypatch.setattr("django.utils.timezone.now", lambda: now)
    later = now + timedelta(minutes=1)
    post(token, BODY | {"scheduled_at": later.isoformat(), "expires_in": 120})
    call_command("runworker", "--once")
    assert Message.objects.get().status == "scheduled"
    if change == "consent":
        ConsentRecord.objects.create(
            contact=Contact.objects.get(),
            purpose="utility",
            granted=False,
            source="test",
            evidence="withdrawn",
        )
    elif change == "template":
        TemplateVersion.objects.update(available=False)
    else:
        later += timedelta(minutes=1)
    monkeypatch.setattr("django.utils.timezone.now", lambda: later)
    call_command("runworker", "--once")
    message = Message.objects.get()
    assert message.status == ("expired" if change == "expiry" else "suppressed")
    assert not message.attempts.exists()
