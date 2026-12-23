import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Contact(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=16, unique=True)
    external_id = models.CharField(max_length=128, blank=True, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(phone__regex=r"^\+[1-9][0-9]{1,14}$"),
                name="contact_e164",
            ),
        )


class ConsentRecord(models.Model):
    contact = models.ForeignKey(Contact, on_delete=models.PROTECT)
    granted = models.BooleanField()
    verified = models.BooleanField(default=False)
    purpose = models.CharField(max_length=64)
    source = models.CharField(max_length=64)
    effective_at = models.DateTimeField(default=timezone.now)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT
    )
    evidence = models.CharField(max_length=255)

    class Meta:
        indexes = (models.Index(fields=["contact", "purpose", "-effective_at", "-id"]),)
        constraints = (
            models.CheckConstraint(
                condition=~models.Q(purpose="")
                & ~models.Q(source="")
                & ~models.Q(evidence=""),
                name="consent_requires_evidence",
            ),
        )
