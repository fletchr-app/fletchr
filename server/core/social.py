"""Sign in with a provider (Google, Apple). One verifier per provider turns a token into `Claims`;
`sign_in` is the same for all of them: an unknown subject never signs in to an existing account (ADR 0005). Linking a provider to an account
happens only while signed in, with a second proof (`link`, `unlink`, ADR 0013)."""

import hashlib
import hmac
import logging
import time
from dataclasses import dataclass

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils.translation import gettext

from . import access
from . import claims as claim_codes
from .models import SocialIdentity, User

logger = logging.getLogger("core")

GOOGLE = "google"
APPLE = "apple"
PROVIDER_NAMES = {GOOGLE: "Google", APPLE: "Apple"}

APPLE_ISSUER = "https://appleid.apple.com"
APPLE_KEYS_URL = "https://appleid.apple.com/auth/keys"
APPLE_TOKEN_URL = "https://appleid.apple.com/auth/token"
APPLE_REVOKE_URL = "https://appleid.apple.com/auth/revoke"


class SocialError(Exception):
    """`code` is what the app reacts to; `status` the HTTP status."""

    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


@dataclass
class Claims:
    sub: str
    email: str
    email_verified: bool
    name: str


def enabled(provider=GOOGLE) -> bool:
    if provider == GOOGLE:
        return bool(settings.GOOGLE_CLIENT_IDS)
    if provider == APPLE:
        return bool(settings.APPLE_CLIENT_ID)
    return False


def _failed(provider) -> SocialError:
    return SocialError("invalid_token", gettext("%(provider)s sign-in failed. Please try again.") % {"provider": PROVIDER_NAMES[provider]}, 401)


def verify_google(id_token) -> Claims:
    """Check signature, expiry, issuer and audience of a Google ID token (the library fetches and caches Google's public certificates)."""
    from google.auth.transport import requests
    from google.oauth2 import id_token as google_id_token

    try:
        info = google_id_token.verify_oauth2_token(id_token, requests.Request(), settings.GOOGLE_CLIENT_IDS)
    except ValueError as e:  # wrong audience, issuer, signature or expired
        logger.info("Google ID token refused: %s", e)
        raise _failed(GOOGLE)
    except Exception:  # certificates not reachable and the like
        logger.exception("Google ID token could not be checked")
        raise _failed(GOOGLE)
    if not info.get("sub"):
        raise _failed(GOOGLE)
    return Claims(sub=info["sub"], email=info.get("email", ""), email_verified=bool(info.get("email_verified")), name=info.get("name", ""))


_apple_keys = None


def _apple_signing_key(id_token):
    """Apple's public key for this token (the library fetches the key set and keeps it for an hour)."""
    global _apple_keys
    import jwt

    if _apple_keys is None:
        _apple_keys = jwt.PyJWKClient(APPLE_KEYS_URL, cache_keys=True, lifespan=3600)
    return _apple_keys.get_signing_key_from_jwt(id_token).key


def _nonce_matches(token_nonce, nonce) -> bool:
    """The app generates a random nonce, hands Apple its SHA-256 (hex; the iOS plugin passes the string on unchanged) and sends us the
    nonce itself. The token carries what Apple was given, so it must equal the hash of what we got."""
    if not nonce or not isinstance(token_nonce, str) or not token_nonce:
        return False
    return hmac.compare_digest(token_nonce, hashlib.sha256(nonce.encode()).hexdigest())


def verify_apple(id_token, nonce) -> Claims:
    """Check signature, expiry, issuer, audience (the bundle ID) and nonce of an Apple identity token. Apple sends no name in it."""
    import jwt

    try:
        key = _apple_signing_key(id_token)
        info = jwt.decode(
            id_token,
            key,
            algorithms=["RS256"],
            audience=settings.APPLE_CLIENT_ID,
            issuer=APPLE_ISSUER,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as e:  # signature, expiry, issuer, audience, or no matching key
        logger.info("Apple identity token refused: %s", e)
        raise _failed(APPLE)
    except Exception:  # keys not reachable and the like
        logger.exception("Apple identity token could not be checked")
        raise _failed(APPLE)
    if not _nonce_matches(info.get("nonce"), nonce):
        logger.info("Apple identity token refused: nonce")
        raise _failed(APPLE)
    # `email_verified` arrives as a boolean or as the string "true".
    verified = info.get("email_verified") in (True, "true")
    return Claims(sub=info["sub"], email=info.get("email", ""), email_verified=verified, name="")


def _apple_client_secret() -> str:
    """The client secret for Apple's token calls: a short-lived JWT signed with the Sign in with Apple key (a .p8 of its own)."""
    import jwt

    with open(settings.APPLE_KEY_FILE) as f:
        private_key = f.read()
    now = int(time.time())
    claims = {"iss": settings.APPLE_TEAM_ID, "iat": now, "exp": now + 300, "aud": APPLE_ISSUER, "sub": settings.APPLE_CLIENT_ID}
    return jwt.encode(claims, private_key, algorithm="ES256", headers={"kid": settings.APPLE_KEY_ID})


def revoke_apple(authorization_code) -> bool:
    """Take the app's access to the person's Apple ID away, as Apple wants when an account is deleted: exchange the one-time code
    from the fresh sign-in for a refresh token, then revoke it. Never raises: the account is gone either way. Returns whether Apple revoked it."""
    import requests

    if not authorization_code:
        return False
    if not (settings.APPLE_KEY_FILE and settings.APPLE_TEAM_ID and settings.APPLE_KEY_ID):
        logger.warning("Apple token not revoked: DJANGO_APPLE_TEAM_ID, DJANGO_APPLE_KEY_ID and DJANGO_APPLE_KEY_FILE are not all set")
        return False
    try:
        secret = _apple_client_secret()
        data = {"client_id": settings.APPLE_CLIENT_ID, "client_secret": secret}
        tokens = requests.post(APPLE_TOKEN_URL, data={**data, "code": authorization_code, "grant_type": "authorization_code"}, timeout=10)
        tokens.raise_for_status()
        refresh = tokens.json().get("refresh_token")
        if not refresh:
            logger.warning("Apple token not revoked: no refresh token in the answer")
            return False
        done = requests.post(APPLE_REVOKE_URL, data={**data, "token": refresh, "token_type_hint": "refresh_token"}, timeout=10)
        done.raise_for_status()
        return True
    except Exception:
        logger.exception("Apple token could not be revoked")
        return False


def _refuse(reason, provider, claims, error):
    # The admin gets the subject for the "attach" path from this line (see specs/design/accounts.md).
    logger.info("Social sign-in refused (%s): %s %s %s", reason, provider, claims.sub, claims.email)
    raise error


def _user_of(provider, subject):
    identity = SocialIdentity.objects.select_related("user").filter(provider=provider, subject=subject).first()
    return identity.user if identity else None


def _existing(user):
    if not user.is_active:
        raise SocialError("invalid_token", gettext("This account cannot sign in."), 401)
    return user, False


def _fallback_name(email) -> str:
    """No name from the provider: the part before the @, but not the gibberish of Apple's relay addresses."""
    local, _, domain = email.partition("@")
    return gettext("New archer") if domain == "privaterelay.appleid.com" else local


def sign_in(provider, claims, invite_code="") -> tuple[User, bool]:
    """The user of this identity, or a new account when a valid code comes with it. Returns (user, created)."""
    user = _user_of(provider, claims.sub)
    if user is not None:
        return _existing(user)
    who = {"provider": PROVIDER_NAMES.get(provider, provider)}
    if not invite_code:
        _refuse("no account", provider, claims, SocialError("no_account", gettext("There is no account for this %(provider)s sign-in yet. Register with your invite code, or sign in to your account and link %(provider)s in Settings.") % who, 403))
    if not claims.email or not claims.email_verified:
        _refuse("email not verified", provider, claims, SocialError("email_unverified", gettext("%(provider)s did not confirm your email address.") % who, 400))
    email = claims.email.strip().lower()
    taken = SocialError("email_taken", gettext("This email address already has an account. Sign in the way you did before and link %(provider)s in Settings.") % who, 409)
    if User.objects.filter(email__iexact=email).exists():
        _refuse("email taken", provider, claims, taken)
    if full := access.accounts_full_message():
        _refuse("server full", provider, claims, SocialError("server_full", full, 403))
    try:
        with transaction.atomic():  # a bad code rolls back everything
            user = User.objects.create_user(email)
            user.set_unusable_password()
            user.save(update_fields=["password"])
            user.profile.name = claims.name.strip()[:150] or _fallback_name(email)
            user.profile.save()
            SocialIdentity.objects.create(user=user, provider=provider, subject=claims.sub)
            claim_codes.redeem_code(invite_code, user)
    except IntegrityError:
        # Two requests with the same new subject: the other one won.
        winner = _user_of(provider, claims.sub)
        if winner is None:
            _refuse("email taken", provider, claims, taken)
        return _existing(winner)
    return user, True


def link(user, provider, claims):
    """Attach the identity of a fresh token to the signed-in account (the caller has checked the second proof). Never merges two accounts."""
    who = {"provider": PROVIDER_NAMES.get(provider, provider)}
    owner = _user_of(provider, claims.sub)
    if owner is not None and owner.pk != user.pk:
        _refuse("identity taken", provider, claims, SocialError("identity_taken", gettext("This %(provider)s sign-in belongs to another account.") % who, 409))
    if user.social_identities.filter(provider=provider).exists():
        raise SocialError("already_linked", gettext("%(provider)s is already linked to this account.") % who, 409)
    try:
        with transaction.atomic():
            SocialIdentity.objects.create(user=user, provider=provider, subject=claims.sub)
    except IntegrityError:  # the same subject or provider in a request at the same time
        raise SocialError("identity_taken", gettext("This %(provider)s sign-in belongs to another account.") % who, 409)
    logger.info("Sign-in method linked: %s %s to user %s", provider, claims.sub, user.pk)


def unlink(user, provider):
    """Take a provider off the account, unless it is the last way in. Apple's token is not revoked: the account stays (ADR 0013)."""
    who = {"provider": PROVIDER_NAMES.get(provider, provider)}
    with transaction.atomic():
        deleted, _ = user.social_identities.filter(provider=provider).delete()
        if not deleted:
            raise SocialError("not_linked", gettext("%(provider)s is not linked to this account.") % who, 404)
        # Checked after the delete, in the same transaction (the error rolls it back): two removals at once cannot both take the last ones.
        if not user.has_usable_password() and not user.social_identities.exists():
            raise SocialError("last_method", gettext("This is the last way to sign in to your account. Link another one first."), 409)
    logger.info("Sign-in method removed: %s from user %s", provider, user.pk)
