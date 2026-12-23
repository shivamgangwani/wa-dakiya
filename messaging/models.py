import uuid

from django.db import models


class Status(models.TextChoices):
    QUEUED = "queued"
    SCHEDULED = "scheduled"
    PROCESSING = "processing"
    ACCEPTED = "accepted"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    EXPIRED = "expired"
    SUPPRESSED = "suppressed"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


class Message(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey("connections.PhoneNumber", on_delete=models.PROTECT)
    contact = models.ForeignKey("contacts.Contact", on_delete=models.PROTECT)
    template = models.ForeignKey("templates.TemplateVersion", on_delete=models.PROTECT)
    parameters = models.JSONField(default=dict)
    provider_id = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status, default=Status.QUEUED)
    priority = models.CharField(max_length=8, default="normal")
    created_at = models.DateTimeField(auto_now_add=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["sender", "provider_id"],
                condition=models.Q(provider_id__isnull=False),
                name="unique_sender_message",
            ),
            models.CheckConstraint(
                condition=~models.Q(provider_id=""), name="nonempty_message_provider_id"
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=Status.values),
                name="known_message_status",
            ),
            models.CheckConstraint(
                condition=models.Q(priority__in=["normal", "urgent"]),
                name="known_message_priority",
            ),
        )
