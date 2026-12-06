"""A new email address counts only after the code mailed to it is typed (ADR 0013). Same code rules as a password reset."""
import hmac
import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext

from . import mail
from .models import INVITE_ALPHABET, EmailChange, User, normalize_code

CHANGE_LIFETIME = timedelta(hours=1)
MAX_WRONG_CODES = 5  # then the open changes of that account are dead
MAX_REQUESTS_PER_HOUR = 3  # per account: nobody can fill a mailbox
CODE_LENGTH = 8


class EmailChangeError(Exception):
    def __init__(self, field, message):
        super().__init__(field)
        self.field = field
        self.message = message


def _hash(code):
    return salted_hmac("fletchr.email-change", normalize_code(code), algorithm="sha256").hexdigest()


def _taken(email, user):
    return User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists()


def _live(user):
    return EmailChange.objects.filter(user=user, created_at__gt=timezone.now() - CHANGE_LIFETIME, attempts__lt=MAX_WRONG_CODES)


def request_change(user, new_email):
    """Mail a code to the new address. The address of the account stays until the code comes back."""
    if EmailChange.objects.filter(user=user, created_at__gt=timezone.now() - timedelta(hours=1)).count() >= MAX_REQUESTS_PER_HOUR:
        raise EmailChangeError("new_email", gettext("Too many requests. Try again in an hour."))
    code = "".join(secrets.choice(INVITE_ALPHABET) for _ in range(CODE_LENGTH))
    EmailChange.objects.create(user=user, new_email=new_email, code_hash=_hash(code))
    mail.send_email_code(new_email, code)


def confirm_change(user, code):
    """Make the address of the matching open change the login. Wrong and expired codes give the same error."""
    changes = list(_live(user))
    wanted = _hash(code)
    match = next((c for c in changes if hmac.compare_digest(c.code_hash, wanted)), None)
    if match is None:
        EmailChange.objects.filter(pk__in=[c.pk for c in changes]).update(attempts=F("attempts") + 1)
        raise EmailChangeError("code", gettext("Invalid or expired code"))
    if _taken(match.new_email, user):  # someone took it in the hour since
        raise EmailChangeError("code", gettext("This address is not available"))
    old = user.email
    try:
        with transaction.atomic():
            user.email = match.new_email
            user.save(update_fields=["email"])
            user.email_changes.all().delete()
    except IntegrityError:  # taken at the same moment
        user.email = old
        raise EmailChangeError("code", gettext("This address is not available"))
    if old.lower() != user.email.lower():
        mail.send_email_changed(old, user.email)
