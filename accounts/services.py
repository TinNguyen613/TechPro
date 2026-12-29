"""All writes for the accounts app. Customers are Django users named by their email."""

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction


class AccountError(Exception):
    """The account cannot be created; the message is shown to the customer."""


def register_customer(*, full_name, email, password):
    email = email.lower()
    try:
        with transaction.atomic():
            return get_user_model().objects.create_user(
                username=email, email=email, password=password, first_name=full_name
            )
    except IntegrityError:
        raise AccountError("Email này đã có tài khoản, hãy đăng nhập.") from None


def upsert_demo_customer(*, email, full_name, password=None):
    """Create or reset a demo account; without a password nobody can log in to it."""
    user, _ = get_user_model().objects.get_or_create(username=email)
    user.email, user.first_name, user.is_active = email, full_name, True
    user.set_password(password)
    user.save()
    return user
