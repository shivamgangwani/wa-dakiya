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


class BusinessAccount(models.Model):
    provider_id = models.CharField(max_length=128, unique=True)
    mode = models.CharField(max_length=8, default="mock")

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(mode="mock"), name="mock_accounts_only"
            ),
        )


class PhoneNumber(models.Model):
    account = models.ForeignKey(BusinessAccount, on_delete=models.PROTECT)
    public_id = models.CharField(max_length=64, unique=True)
    provider_id = models.CharField(max_length=128, unique=True)
    phone = models.CharField(max_length=16)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(phone__regex=r"^\+[1-9][0-9]{1,14}$"),
                name="sender_e164",
            ),
        )
