import hashlib
import secrets

from django.db import transaction
from django.utils import timezone

from .models import APIKey, Application

SCOPES = ("messages:send", "messages:urgent")


class APIError(Exception):
    def __init__(self, status, code, detail, *, retry_after=None):
        self.status = status
        self.code = code
        self.detail = detail
        self.retry_after = retry_after


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


@transaction.atomic
def issue_key(name, scopes, rotate=False):
    if not scopes or not set(scopes).issubset(SCOPES):
        raise ValueError("Invalid scopes")
    app, _ = Application.objects.select_for_update().get_or_create(name=name)
    if rotate:
        APIKey.objects.filter(application=app, revoked_at=None).update(
            revoked_at=timezone.now()
        )
    token = secrets.token_urlsafe(32)
    APIKey.objects.create(
        application=app, scopes=sorted(set(scopes)), digest=digest(token)
    )
    return token


@transaction.atomic
def authenticate(token):
    key = APIKey.objects.filter(digest=digest(token), revoked_at=None).first()
    if not key:
        return None
    app = Application.objects.select_for_update().get(pk=key.application_id)
    now = timezone.now()
    minute = now.replace(second=0, microsecond=0)
    if app.window_start != minute:
        app.window_start = minute
        app.request_count = 0
    if app.request_count >= app.requests_per_minute:
        raise APIError(
            429,
            "rate_limited",
            "Application limit reached.",
            retry_after=60 - now.second,
        )
    app.request_count += 1
    app.save(update_fields=["window_start", "request_count"])
    return key
