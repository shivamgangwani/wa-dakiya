from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Installation user, defined before the first auth migration."""


class Role(models.TextChoices):
    ADMINISTRATOR = "administrator", "Administrator"
    MANAGER = "manager", "Manager"
    AGENT = "agent", "Agent"
    DEVELOPER = "developer", "Developer"


class RoleGrant(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="grants")
    role = models.CharField(max_length=16, choices=Role)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=["user", "role"], name="unique_user_role"),
            models.CheckConstraint(
                condition=models.Q(role__in=Role.values), name="known_role"
            ),
        )


class BusinessSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    timezone = models.CharField(max_length=128, default="UTC")

    class Meta:
        constraints = (
            models.CheckConstraint(condition=models.Q(id=1), name="one_business"),
        )


class AuditEvent(models.Model):
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=32)
    target_user = models.ForeignKey(
        User, null=True, on_delete=models.PROTECT, related_name="+"
    )
    before = models.CharField(max_length=128, blank=True)
    after = models.CharField(max_length=128, blank=True)
