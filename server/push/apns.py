"""Apple Push Notification service over HTTP/2, for iPhones (ADR 0012). `fcm.py` does the same for Android.

Push for iOS is on only when `DJANGO_APNS_KEY_FILE`, `DJANGO_APNS_KEY_ID`, the team ID and the bundle ID are set. `client()` is the one place
that opens a connection to Apple; the tests replace it. TestFlight and App Store builds use the production host; a debug build from Xcode
would need the sandbox host, and there are none.
"""
import logging
import threading
import time

from django.conf import settings

log = logging.getLogger(__name__)

HOST = "https://api.push.apple.com"
TIMEOUT = (2, 3)  # connect, read: a slow Apple must not hold up saving a note
OK, GONE, FAILED = "ok", "gone", "failed"
# What Apple answers when a token can never work again: the app was uninstalled, or the token is from another app or environment.
GONE_REASONS = {"Unregistered", "BadDeviceToken", "DeviceTokenNotForTopic"}
# The provider token is valid for an hour; Apple wants a new one at least every 60 minutes and not more often than every 20.
TOKEN_LIFETIME_S = 50 * 60

_lock = threading.Lock()
_client = None
_provider: tuple[str, float] | None = None  # (token, made at)


def configured() -> bool:
    return bool(settings.APNS_KEY_FILE and settings.APNS_KEY_ID and settings.APPLE_TEAM_ID and settings.APPLE_CLIENT_ID)


def provider_token() -> str:
    """The signed token that tells Apple who we are, made again after 50 minutes."""
    global _provider
    import jwt

    with _lock:
        if _provider is None or time.monotonic() - _provider[1] > TOKEN_LIFETIME_S:
            with open(settings.APNS_KEY_FILE) as f:
                key = f.read()
            token = jwt.encode({"iss": settings.APPLE_TEAM_ID, "iat": int(time.time())}, key, algorithm="ES256", headers={"kid": settings.APNS_KEY_ID})
            _provider = (token, time.monotonic())
        return _provider[0]


def client():
    """The HTTP/2 client, one per process, or None when push for iPhones is off or the key cannot be used."""
    global _client
    if not configured():
        return None
    if _client is None:
        try:
            import httpx

            provider_token()  # fails here, once, when the key file is missing or not a key
            _client = httpx.Client(http2=True, base_url=HOST, timeout=httpx.Timeout(TIMEOUT[1], connect=TIMEOUT[0]))
        except Exception:
            log.exception("Push for iPhones is off: cannot use the key %s", settings.APNS_KEY_FILE)
            return None
    return _client


def available() -> bool:
    return client() is not None


def send(token, payload, collapse_id=None):
    """Send one notification to one iPhone. Returns OK, GONE (delete the device) or FAILED. Never raises.

    `payload` is the whole JSON body (`aps` and our data); `collapse_id` makes the next notification with the same one replace this one.
    """
    http = client()
    if http is None:
        return FAILED
    headers = {
        "authorization": f"bearer {provider_token()}",
        "apns-topic": settings.APPLE_CLIENT_ID,
        "apns-push-type": "alert",
        "apns-priority": "10",
        "apns-expiration": str(int(time.time()) + 7 * 86400),
    }
    if collapse_id:
        headers["apns-collapse-id"] = collapse_id[:64]
    try:
        answer = http.post(f"/3/device/{token}", json=payload, headers=headers)
    except Exception:
        log.exception("Push to an iPhone failed")
        return FAILED
    if answer.status_code == 200:
        return OK
    try:
        reason = answer.json().get("reason", "")
    except ValueError:
        reason = ""
    if answer.status_code == 410 or reason in GONE_REASONS:
        return GONE
    if answer.status_code == 403 or reason in {"InvalidProviderToken", "ExpiredProviderToken", "MissingProviderToken"}:
        log.error("Apple refused the push credentials (%s, %s): check the key, key ID and team ID", answer.status_code, reason)
    elif answer.status_code == 400:
        log.error("Apple refused a message: %s", reason)
    else:
        log.warning("Apple answered %s (%s)", answer.status_code, reason)
    return FAILED
