from django.db import models


class Application(models.Model):
    name = models.SlugField(max_length=100, unique=True)
    requests_per_minute = models.PositiveIntegerField(default=600)
    window_start = models.DateTimeField(null=True)
    request_count = models.PositiveIntegerField(default=0)


class APIKey(models.Model):
    application = models.ForeignKey(Application, on_delete=models.PROTECT)
    digest = models.CharField(max_length=64, unique=True)
    scopes = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True)


class IdempotencyRecord(models.Model):
    application = models.ForeignKey(Application, on_delete=models.PROTECT)
    key = models.CharField(max_length=128)
    route = models.CharField(max_length=128)
    payload_hash = models.CharField(max_length=64)
    message = models.OneToOneField("messaging.Message", on_delete=models.PROTECT)
    receipt = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["application", "key"], name="unique_application_request"
            ),
        )
