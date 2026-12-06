"""The mails the server sends. Texts follow the language of the request (Accept-Language)."""
import logging
import threading

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils.translation import gettext

log = logging.getLogger(__name__)


def _deliver(message):
    try:
        message.send()
    except Exception:  # a mail that cannot be sent must not show in the answer: it would tell who has an account
        log.exception("Could not send mail %r", message.subject)


def run_in_background(function, *args):
    threading.Thread(target=function, args=args, daemon=True).start()


def send(to, subject, body):
    """Send in the background, so the answer takes as long for an address we know as for one we do not."""
    run_in_background(_deliver, EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [to]))


def send_reset_code(user, code):
    shown = f"{code[:4]}-{code[4:]}"
    if settings.SITE_URL:
        body = gettext(
            "Someone asked to reset the password of your Fletchr account.\n\n"
            "On your phone, tap this link to open the app:\n%(link)s\n\n"
            "Or type your code in the app.\n"
            "Your code: %(code)s\n\n"
            "It works for one hour. If this was not you, ignore this mail: "
            "your password stays as it is."
        ) % {"link": f"{settings.SITE_URL}/reset/{code}", "code": shown}
    else:
        body = gettext(
            "Someone asked to reset the password of your Fletchr account.\n\n"
            "Your code: %(code)s\n\n"
            "Type it in the app. It works for one hour. If this was not you, ignore this mail: "
            "your password stays as it is."
        ) % {"code": shown}
    send(user.email, gettext("Fletchr: reset your password"), body)


def send_password_changed(user):
    send(
        user.email,
        gettext("Fletchr: your password was changed"),
        gettext(
            "The password of your Fletchr account was changed just now.\n\n"
            "If this was you, there is nothing to do. If not, set a new password in the app "
            "(Sign in, then Forgot password?) and check who else knows your email password."
        ),
    )


def send_email_code(address, code):
    shown = f"{code[:4]}-{code[4:]}"
    body = gettext(
        "Someone wants to use this address for a Fletchr account.\n\n"
        "Your code: %(code)s\n\n"
        "Type it in the app. It works for one hour. If this was not you, ignore this mail: "
        "nothing changes."
    ) % {"code": shown}
    send(address, gettext("Fletchr: confirm your email address"), body)


def _not_you():
    return gettext(
        "If this was you, there is nothing to do. If not, sign in, look at Settings, Sign-in, "
        "and tell the operator of the server."
    )


def send_email_changed(old_address, new_address):
    send(
        old_address,
        gettext("Fletchr: your email address was changed"),
        gettext("Your Fletchr account now signs in with %(address)s instead of this address.\n\n") % {"address": new_address} + _not_you(),
    )


def send_method_linked(user, provider_name):
    send(
        user.email,
        gettext("Fletchr: a new way to sign in"),
        gettext("%(provider)s can now sign in to your Fletchr account.\n\n") % {"provider": provider_name} + _not_you(),
    )


def send_method_removed(user, provider_name):
    send(
        user.email,
        gettext("Fletchr: a way to sign in was removed"),
        gettext("%(provider)s can no longer sign in to your Fletchr account.\n\n") % {"provider": provider_name} + _not_you(),
    )


def send_password_set(user):
    send(
        user.email,
        gettext("Fletchr: your account has a password now"),
        gettext("Your Fletchr account can now also sign in with this email address and a password.\n\n") + _not_you(),
    )

