from django.db import models


class Credential(models.Model):
    """Single installation credential until provider account setup is available."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    ciphertext = models.BinaryField()

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(id=1), name="one_installation_credential"
            ),
        )
