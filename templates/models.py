from django.db import models


class TemplateVersion(models.Model):
    account = models.ForeignKey("connections.BusinessAccount", on_delete=models.PROTECT)
    provider_id = models.CharField(max_length=128)
    name = models.CharField(max_length=128)
    locale = models.CharField(max_length=32)
    revision = models.PositiveIntegerField(default=1)
    category = models.CharField(max_length=32)
    status = models.CharField(max_length=32, default="pending")
    available = models.BooleanField(default=False)
    components = models.JSONField(default=list)

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["account", "provider_id", "locale", "revision"],
                name="unique_template_revision",
            ),
            models.CheckConstraint(
                condition=models.Q(revision__gt=0), name="positive_revision"
            ),
        )
