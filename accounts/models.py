from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Installation user, defined before the first auth migration."""
