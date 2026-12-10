"""Coach tools in the browser: the refresh token in an HttpOnly cookie, and the page under /web/ (core/web.py)."""

from datetime import timedelta

import pytest
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from core.models import RotatedRefresh, User
from core.tokens import ROTATION_GRACE
from core.web import COOKIE, COOKIE_PATH

WEB = {"HTTP_X_FLETCHR_CLIENT": "web"}
pytestmark = pytest.mark.django_db


@pytest.fixture
def user():
    return User.objects.create_user(email="coach@example.com", password="pw-long-enough-1")


def sign_in(client, **headers):
    return client.post("/api/token/", {"email": "coach@example.com", "password": "pw-long-enough-1"}, format="json", **headers)


def test_the_phone_gets_both_tokens_in_the_body_and_no_cookie(user):
    response = sign_in(APIClient())
    assert response.status_code == 200
    assert {"access", "refresh"} <= set(response.data)
    assert COOKIE not in response.cookies


def test_the_browser_gets_the_refresh_token_as_an_httponly_cookie_only(user):
    response = sign_in(APIClient(), **WEB)
    assert response.status_code == 200
    assert "access" in response.data and "refresh" not in response.data
    cookie = response.cookies[COOKIE]
    assert cookie.value
    assert cookie["httponly"] and cookie["samesite"] == "Strict" and cookie["path"] == COOKIE_PATH
    assert int(cookie["max-age"]) == 30 * 24 * 3600


def test_a_failed_sign_in_sets_no_cookie(user):
    response = APIClient().post("/api/token/", {"email": "coach@example.com", "password": "wrong"}, format="json", **WEB)
    assert response.status_code == 401
    assert COOKIE not in response.cookies


def test_refresh_reads_the_cookie_rotates_it_and_revokes_the_old_one(user):
    client = APIClient()
    old = sign_in(client, **WEB).cookies[COOKIE].value
    response = client.post("/api/token/refresh/", {}, format="json", **WEB)
    assert response.status_code == 200
    assert "access" in response.data and "refresh" not in response.data
    new = response.cookies[COOKIE].value
    assert new and new != old
    assert BlacklistedToken.objects.filter(token__token=old).exists()
    # The old cookie no longer works once the short grace is over, and the refusal clears the cookie.
    RotatedRefresh.objects.update(rotated_at=timezone.now() - ROTATION_GRACE - timedelta(seconds=1))
    stale = APIClient()
    stale.cookies[COOKIE] = old
    refused = stale.post("/api/token/refresh/", {}, format="json", **WEB)
    assert refused.status_code == 401
    assert refused.cookies[COOKIE].value == ""


def test_refresh_without_the_header_ignores_the_cookie(user):
    client = APIClient()
    sign_in(client, **WEB)
    response = client.post("/api/token/refresh/", {}, format="json")
    assert response.status_code == 400  # the phone's way: the token must be in the body


def test_refresh_ignores_a_token_in_the_body_from_the_browser(user):
    phone = sign_in(APIClient()).data["refresh"]
    response = APIClient().post("/api/token/refresh/", {"refresh": phone}, format="json", **WEB)
    assert response.status_code in (400, 401)  # no cookie: refused, the body is not read


def test_refresh_without_a_cookie_is_refused(user):
    response = APIClient().post("/api/token/refresh/", {}, format="json", **WEB)
    assert response.status_code in (400, 401)


def test_the_phone_refresh_still_works(user):
    refresh = sign_in(APIClient()).data["refresh"]
    response = APIClient().post("/api/token/refresh/", {"refresh": refresh}, format="json")
    assert response.status_code == 200
    assert "refresh" in response.data


def test_sign_out_revokes_the_cookie_and_clears_it(user):
    client = APIClient()
    token = sign_in(client, **WEB).cookies[COOKIE].value
    response = client.post("/api/token/blacklist/", {}, format="json", **WEB)
    assert response.status_code == 200
    assert response.cookies[COOKIE].value == ""
    assert BlacklistedToken.objects.filter(token__token=token).exists()


def test_sign_out_without_a_cookie_still_clears_it(user):
    response = APIClient().post("/api/token/blacklist/", {}, format="json", **WEB)
    assert response.status_code in (400, 401)
    assert response.cookies[COOKIE].value == ""


@pytest.fixture
def built(tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "web.html").write_text("<!doctype html><title>Fletchr</title>")
    with override_settings(WEB_ROOT=tmp_path):
        yield tmp_path


@pytest.mark.parametrize("path", ["/web/", "/web/teams/3/checklists", "/web/sign-in"])
def test_every_path_under_web_is_the_app_with_a_strict_policy(built, client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert b"<title>Fletchr</title>" in response.content
    assert response["Cache-Control"] == "no-cache"
    policy = response["Content-Security-Policy"]
    assert "script-src 'self'" in policy and "frame-ancestors 'none'" in policy and "unsafe-eval" not in policy
    assert response["X-Frame-Options"] == "DENY"


def test_photos_come_from_this_server_only_without_a_bucket(built, client):
    with override_settings(S3_BUCKET="", S3_ENDPOINT=""):
        policy = client.get("/web/")["Content-Security-Policy"]
    assert "img-src 'self' data: blob:" in policy and "media-src 'self';" in policy


def test_with_a_bucket_photos_and_videos_may_come_from_its_endpoint(built, client):
    with override_settings(S3_BUCKET="fletchr", S3_ENDPOINT="https://s3.example.com/"):
        policy = client.get("/web/")["Content-Security-Policy"]
    sources = "'self' https://s3.example.com https://*.s3.example.com"
    assert f"img-src {sources} data: blob:" in policy and f"media-src {sources};" in policy
    assert "connect-src 'self';" in policy and "script-src 'self';" in policy


def test_without_a_build_the_page_says_so(tmp_path, client):
    with override_settings(WEB_ROOT=tmp_path):
        response = client.get("/web/")
    assert response.status_code == 404


def test_the_root_leads_to_the_web_tools(client):
    response = client.get("/")
    assert response.status_code == 302 and response["Location"] == "/web/"


def test_the_api_gets_no_page_policy(client):
    response = client.get("/api/health/")
    assert "Content-Security-Policy" not in response


def test_without_google_sign_in_the_page_loads_nothing_from_google(built, client):
    with override_settings(GOOGLE_CLIENT_IDS=[]):
        response = client.get("/web/sign-in")
    assert "accounts.google.com" not in response["Content-Security-Policy"] and "frame-src" not in response["Content-Security-Policy"]
    assert response["Referrer-Policy"] == "same-origin"
    assert response.get("Cross-Origin-Opener-Policy") != "same-origin-allow-popups"


def test_with_google_sign_in_the_page_may_load_its_button(built, client):
    with override_settings(GOOGLE_CLIENT_IDS=["web-client.apps.googleusercontent.com"]):
        response = client.get("/web/sign-in")
    policy = response["Content-Security-Policy"]
    assert "script-src 'self' https://accounts.google.com/gsi/client;" in policy
    assert "connect-src 'self' https://accounts.google.com/gsi/;" in policy
    assert "frame-src https://accounts.google.com/gsi/;" in policy
    assert "style-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/style;" in policy
    assert "frame-ancestors 'none'" in policy and "unsafe-eval" not in policy
    assert response["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response["Cross-Origin-Opener-Policy"] == "same-origin-allow-popups"
