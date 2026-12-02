"""Coach tools in the browser (specs/design/web-coach-tools.md).

Sign-in: with the header `X-Fletchr-Client: web` the token routes keep the refresh token in an HttpOnly cookie instead of the
JSON, so a script on the page can never read it. Without the header they work as before (the phone app).

The page: the web build lies under WEB_ROOT/web/ (WhiteNoise serves its files); every other path under /web/ answers web.html,
so links into the single-page app work. Every answer under /web/ carries a strict Content Security Policy.

Google sign-in (where the server offers it): Google Identity Services renders the button from accounts.google.com/gsi/, so the
policy allows that path, the opener policy lets its popup talk back, and other sites may see our origin as the referrer.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponse, HttpResponseNotFound
from rest_framework import status
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView

from . import social
from .views import GoogleSignInView, SafeTokenRefreshView

COOKIE = "fletchr_refresh"
COOKIE_PATH = "/api/token/"
CLIENT_HEADER = "HTTP_X_FLETCHR_CLIENT"
GSI = "https://accounts.google.com/gsi/"

def bucket_sources() -> str:
    """Where photos and videos come from besides this server: with an S3 bucket the media routes redirect into it, and the
    policy checks the target of a redirect too. The bucket may be addressed by path or as a subdomain of the endpoint."""
    if not settings.S3_BUCKET or not settings.S3_ENDPOINT:
        return ""
    parts = urlsplit(settings.S3_ENDPOINT)
    if not parts.scheme or not parts.netloc:
        return ""
    return f" {parts.scheme}://{parts.netloc} {parts.scheme}://*.{parts.netloc}"


def content_security_policy() -> str:
    media = "'self'" + bucket_sources()
    # The sources of Google's guide (developers.google.com/identity/gsi/web/guides/get-google-api-clientid), only with sign-in on.
    google = social.enabled(social.GOOGLE)
    return "; ".join([
        "default-src 'self'",
        "script-src 'self'" + (f" {GSI}client" if google else ""),
        "connect-src 'self'" + (f" {GSI}" if google else ""),
        *([f"frame-src {GSI}"] if google else []),
        f"img-src {media} data: blob:",
        f"media-src {media}",
        # Ionic's components set inline styles.
        "style-src 'self' 'unsafe-inline'" + (f" {GSI}style" if google else ""),
        "font-src 'self'",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'self'",
    ])


def is_web(request) -> bool:
    return request.META.get(CLIENT_HEADER) == "web"


def set_refresh_cookie(request, response, token: str):
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        path=COOKIE_PATH,
        # Over plain HTTP only while developing (DEBUG); a browser accepts a Secure cookie from http://localhost too.
        secure=request.is_secure() or not settings.DEBUG,
        httponly=True,
        samesite="Strict",
    )


def clear_refresh_cookie(response):
    response.delete_cookie(COOKIE, path=COOKIE_PATH, samesite="Strict")


def move_refresh_to_cookie(request, response):
    """For the web: the new refresh token goes into the cookie and out of the JSON."""
    ok = response.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED)
    if is_web(request) and ok and isinstance(response.data, dict) and "refresh" in response.data:
        set_refresh_cookie(request, response, response.data.pop("refresh"))
    return response


class CookieRefreshMixin:
    # For the web: the refresh token comes from the cookie, never from the body.

    def get_serializer(self, *args, **kwargs):
        if is_web(self.request):
            kwargs["data"] = {"refresh": self.request.COOKIES.get(COOKIE, "")}
        return super().get_serializer(*args, **kwargs)


class WebTokenObtainPairView(TokenObtainPairView):
    """Sign in with email and password. With the header `X-Fletchr-Client: web` the refresh token is set as an HttpOnly
    cookie instead of being in the answer."""

    def post(self, request, *args, **kwargs):
        return move_refresh_to_cookie(request, super().post(request, *args, **kwargs))


class WebTokenRefreshView(CookieRefreshMixin, SafeTokenRefreshView):
    """A new access token (and a new refresh token, the old one is revoked). With the header `X-Fletchr-Client: web` the
    refresh token is read from and written to the cookie; the body is ignored. 401 when the account no longer exists."""

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if is_web(self.request) and response.status_code in (status.HTTP_400_BAD_REQUEST, status.HTTP_401_UNAUTHORIZED):
            clear_refresh_cookie(response)  # expired, revoked or missing: the browser signs in again
        return response

    def post(self, request, *args, **kwargs):
        return move_refresh_to_cookie(request, super().post(request, *args, **kwargs))


class WebTokenBlacklistView(CookieRefreshMixin, TokenBlacklistView):
    """Revoke a refresh token (sign out). With the header `X-Fletchr-Client: web` the cookie's token, and the cookie is
    cleared."""

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        if is_web(self.request):
            clear_refresh_cookie(response)
        return response

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if is_web(request):
            clear_refresh_cookie(response)
        return response


class WebGoogleSignInView(GoogleSignInView):
    """Sign in with a Google ID token. With an invite or claim code it registers a new account instead (never without one).
    With the header `X-Fletchr-Client: web` the refresh token is set as an HttpOnly cookie instead of being in the answer."""

    # Not by overriding `post`: that would drop the schema `GoogleSignInView.post` declares with @extend_schema.
    def finalize_response(self, request, response, *args, **kwargs):
        return super().finalize_response(request, move_refresh_to_cookie(request, response), *args, **kwargs)


def web_app(request, rest=""):
    """web.html for every path under /web/ that is not a file of the build."""
    page = settings.WEB_ROOT / "web" / "web.html"
    try:
        html = page.read_bytes()
    except FileNotFoundError:
        return HttpResponseNotFound("The web tools are not built on this server (npm run build-web).", content_type="text/plain")
    response = HttpResponse(html, content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"
    return response


class WebHeadersMiddleware:
    """A strict Content Security Policy on every answer under /web/, files from WhiteNoise included."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith("/web/"):
            response["Content-Security-Policy"] = content_security_policy()
            response["X-Frame-Options"] = "DENY"
            google = social.enabled(social.GOOGLE)
            # Google's script is a cross-origin request and its button opens a popup that reports back to this page.
            response["Referrer-Policy"] = "strict-origin-when-cross-origin" if google else "same-origin"
            if google:
                response["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
            response["X-Content-Type-Options"] = "nosniff"
        return response
