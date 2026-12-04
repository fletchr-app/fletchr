import hashlib
import logging
import time
from unittest import mock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives import serialization

from core import social
from core.models import Invite, Role, SocialIdentity, TeamMember, User

URL = "/api/auth/apple/"
BUNDLE = "de.fletchr.app"


@pytest.fixture(autouse=True)
def apple_on(settings):
    settings.APPLE_CLIENT_ID = BUNDLE


@pytest.fixture
def token_of(monkeypatch, db):
    """The verifier answers with the claims registered for the token string (and refuses a wrong nonce)."""
    known = {}

    def verify(token, nonce):
        if token not in known or nonce != "nonce-1":
            raise social.SocialError("invalid_token", "bad", 401)
        return known[token]

    monkeypatch.setattr("core.social.verify_apple", verify)

    def make(sub="apple-1", email="abc123@privaterelay.appleid.com", verified=True):
        known[sub] = social.Claims(sub=sub, email=email, email_verified=verified, name="")
        return sub

    return make


def sign_in(client_for, token, code=None, name=None, nonce="nonce-1"):
    body = {"id_token": token, "nonce": nonce, **({"invite_code": code} if code else {}), **({"name": name} if name is not None else {})}
    return client_for().post(URL, body, format="json")


def test_a_known_subject_signs_in(client_for, token_of, make_user):
    user = make_user("me@x.test")
    SocialIdentity.objects.create(user=user, provider="apple", subject="apple-1")
    res = sign_in(client_for, token_of("apple-1"))
    assert res.status_code == 200 and res.data["user"]["id"] == user.pk and res.data["access"] and res.data["refresh"]
    assert res.data["user"]["sign_in_providers"] == ["apple"]


def test_an_unknown_subject_without_a_code_is_refused_and_logged(client_for, token_of, caplog):
    caplog.set_level(logging.INFO, logger="core")
    res = sign_in(client_for, token_of("apple-9"))
    assert res.status_code == 403 and res.data["code"] == "no_account"
    assert "Apple sign-in" in res.data["detail"]
    assert not SocialIdentity.objects.exists()
    assert "Social sign-in refused (no account): apple apple-9 abc123@privaterelay.appleid.com" in caplog.text


def test_an_invite_creates_the_account_with_the_name_from_the_app(client_for, token_of, club, invite):
    res = sign_in(client_for, token_of(), invite.code, name="Nina Neu")
    assert res.status_code == 201
    user = User.objects.get(email="abc123@privaterelay.appleid.com")
    assert not user.has_usable_password() and user.profile.name == "Nina Neu"
    assert TeamMember.objects.get(user=user, team=club["a"]).role == Role.ARCHER
    assert SocialIdentity.objects.get(user=user).provider == "apple"
    assert res.data["user"]["has_password"] is False and res.data["user"]["sign_in_providers"] == ["apple"]
    assert Invite.objects.get(pk=invite.pk).used_by == user


def test_no_name_on_a_relay_address_gets_a_neutral_name(client_for, token_of, invite):
    sign_in(client_for, token_of(), invite.code)
    assert User.objects.get(email="abc123@privaterelay.appleid.com").profile.name == "New archer"


def test_no_name_on_a_real_address_uses_the_part_before_the_at(client_for, token_of, invite):
    sign_in(client_for, token_of(email="Nina@Example.test"), invite.code)
    assert User.objects.get(email="nina@example.test").profile.name == "nina"


def test_an_address_of_another_account_is_refused_and_not_merged(client_for, token_of, make_user, invite):
    make_user("nina@example.test")
    res = sign_in(client_for, token_of(email="Nina@Example.test"), invite.code)
    assert res.status_code == 409 and res.data["code"] == "email_taken" and "Apple" in res.data["detail"]
    assert not SocialIdentity.objects.exists()
    invite.refresh_from_db()
    assert invite.used_at is None


def test_an_unverified_address_is_refused(client_for, token_of, invite):
    res = sign_in(client_for, token_of(verified=False), invite.code)
    assert res.status_code == 400 and res.data["code"] == "email_unverified" and "Apple" in res.data["detail"]


def test_a_wrong_nonce_is_refused(client_for, token_of):
    res = sign_in(client_for, token_of(), nonce="other")
    assert res.status_code == 401 and res.data["code"] == "invalid_token"


def test_the_endpoint_is_off_without_a_client_id(client_for, token_of, settings):
    settings.APPLE_CLIENT_ID = ""
    assert sign_in(client_for, token_of()).status_code == 404


def test_the_health_check_says_whether_apple_is_offered(client_for, settings):
    assert client_for().get("/api/health/").data["apple"] is True
    settings.APPLE_CLIENT_ID = ""
    assert client_for().get("/api/health/").data["apple"] is False


def test_the_text_is_german_on_request(client_for, token_of):
    res = client_for().post(URL, {"id_token": token_of(), "nonce": "nonce-1"}, format="json", HTTP_ACCEPT_LANGUAGE="de")
    assert res.status_code == 403 and "Apple" in res.data["detail"] and "Konto" in res.data["detail"]


# --- the verifier itself, with a key of our own instead of Apple's ----------------------------------

@pytest.fixture
def apple_key(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr("core.social._apple_signing_key", lambda token: key.public_key())
    return key


def apple_token(key, **over):
    now = int(time.time())
    claims = {"iss": social.APPLE_ISSUER, "aud": BUNDLE, "sub": "001.abc", "iat": now, "exp": now + 600, "nonce": hashlib.sha256(b"raw-nonce").hexdigest(), "email": "a@privaterelay.appleid.com", "email_verified": "true", **over}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256")


def test_a_good_token_gives_the_claims(apple_key):
    claims = social.verify_apple(apple_token(apple_key), "raw-nonce")
    assert claims == social.Claims(sub="001.abc", email="a@privaterelay.appleid.com", email_verified=True, name="")


def test_email_verified_may_be_a_boolean_or_a_string(apple_key):
    assert social.verify_apple(apple_token(apple_key, email_verified=True), "raw-nonce").email_verified
    assert not social.verify_apple(apple_token(apple_key, email_verified="false"), "raw-nonce").email_verified
    assert not social.verify_apple(apple_token(apple_key, email_verified=None), "raw-nonce").email_verified


def test_the_token_carries_the_hash_of_the_nonce(apple_key):
    hashed = hashlib.sha256(b"raw-nonce").hexdigest()
    assert social.verify_apple(apple_token(apple_key, nonce=hashed), "raw-nonce").sub == "001.abc"


@pytest.mark.parametrize(
    "over, nonce",
    [
        ({"aud": "com.other.app"}, "raw-nonce"),
        ({"iss": "https://evil.example"}, "raw-nonce"),
        ({"exp": int(time.time()) - 10}, "raw-nonce"),
        ({"nonce": "something-else"}, "raw-nonce"),
        ({"nonce": "raw-nonce"}, "raw-nonce"),  # the plain nonce is not what the app hands Apple
        ({"nonce": None}, "raw-nonce"),
        ({}, ""),
        ({"sub": None}, "raw-nonce"),
    ],
)
def test_a_bad_token_is_refused(apple_key, over, nonce):
    with pytest.raises(social.SocialError) as e:
        social.verify_apple(apple_token(apple_key, **over), nonce)
    assert e.value.code == "invalid_token" and e.value.status == 401


def test_a_token_signed_with_another_key_is_refused(apple_key):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(social.SocialError):
        social.verify_apple(apple_token(other), "raw-nonce")


def test_keys_that_cannot_be_fetched_refuse_the_token(monkeypatch):
    def boom(token):
        raise OSError("no network")

    monkeypatch.setattr("core.social._apple_signing_key", boom)
    with pytest.raises(social.SocialError) as e:
        social.verify_apple("a.b.c", "n")
    assert e.value.status == 401


# --- privacy -----------------------------------------------------------------------------------

@pytest.fixture
def apple_user(make_user):
    user = make_user("a@privaterelay.appleid.com")
    user.set_unusable_password()
    user.save()
    SocialIdentity.objects.create(user=user, provider="apple", subject="apple-a")
    return user


def test_export_needs_a_fresh_apple_token_of_this_account(client_for, token_of, apple_user):
    c = client_for(apple_user)
    base = {"provider": "apple", "nonce": "nonce-1"}
    assert c.post("/api/me/export/", {**base, "id_token": "unknown"}, format="json").status_code == 400
    token_of("apple-other")
    assert c.post("/api/me/export/", {**base, "id_token": "apple-other"}, format="json").status_code == 400
    token_of("apple-a")
    assert c.post("/api/me/export/", {"id_token": "apple-a", "nonce": "nonce-1"}, format="json").status_code == 400  # a Google proof is not an Apple one
    res = c.post("/api/me/export/", {**base, "id_token": "apple-a"}, format="json")
    assert res.status_code == 200 and res.data["sign_in"][0]["provider"] == "apple"


def test_deleting_the_account_revokes_the_apple_token(client_for, token_of, apple_user):
    token_of("apple-a")
    body = {"provider": "apple", "nonce": "nonce-1", "id_token": "apple-a", "authorization_code": "code-1", "confirm": "DELETE ACCOUNT"}
    with mock.patch("core.social.revoke_apple", return_value=True) as revoke:
        res = client_for(apple_user).post("/api/me/delete-account/", body, format="json")
    assert res.status_code == 200 and not User.objects.filter(pk=apple_user.pk).exists()
    revoke.assert_called_once_with("code-1")


def test_a_failed_revoke_does_not_undo_the_deletion(client_for, token_of, apple_user, settings, tmp_path):
    token_of("apple-a")
    settings.APPLE_TEAM_ID, settings.APPLE_KEY_ID = "TEAM123456", "KEY1234567"
    settings.APPLE_KEY_FILE = str(tmp_path / "missing.p8")
    body = {"provider": "apple", "nonce": "nonce-1", "id_token": "apple-a", "authorization_code": "code-1", "confirm": "DELETE ACCOUNT"}
    res = client_for(apple_user).post("/api/me/delete-account/", body, format="json")
    assert res.status_code == 200 and not User.objects.filter(pk=apple_user.pk).exists()


# --- the revoke call ---------------------------------------------------------------------------

@pytest.fixture
def key_file(settings, tmp_path):
    key = ec.generate_private_key(ec.SECP256R1())
    path = tmp_path / "AuthKey.p8"
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    settings.APPLE_TEAM_ID, settings.APPLE_KEY_ID, settings.APPLE_KEY_FILE = "TEAM123456", "KEY1234567", str(path)
    return key


def fake_post(answers):
    calls = []

    def post(url, data, timeout):
        calls.append((url, data))
        response = mock.Mock()
        response.json.return_value = answers.get(url, {})
        return response

    return post, calls


def test_revoke_exchanges_the_code_and_revokes_the_refresh_token(key_file):
    post, calls = fake_post({social.APPLE_TOKEN_URL: {"refresh_token": "r-1"}})
    with mock.patch("requests.post", post):
        assert social.revoke_apple("code-1") is True
    (url1, data1), (url2, data2) = calls
    assert url1 == social.APPLE_TOKEN_URL and data1["grant_type"] == "authorization_code" and data1["code"] == "code-1"
    assert url2 == social.APPLE_REVOKE_URL and data2["token"] == "r-1" and data2["token_type_hint"] == "refresh_token"
    secret = jwt.decode(data1["client_secret"], key_file.public_key(), algorithms=["ES256"], audience=social.APPLE_ISSUER)
    assert secret["iss"] == "TEAM123456" and secret["sub"] == BUNDLE
    assert jwt.get_unverified_header(data1["client_secret"])["kid"] == "KEY1234567"


def test_revoke_does_nothing_without_a_code_or_without_the_key(key_file, settings):
    with mock.patch("requests.post") as post:
        assert social.revoke_apple("") is False
        settings.APPLE_KEY_FILE = ""
        assert social.revoke_apple("code-1") is False
    post.assert_not_called()


def test_revoke_never_raises(key_file):
    with mock.patch("requests.post", side_effect=OSError("no network")):
        assert social.revoke_apple("code-1") is False
    post, _ = fake_post({})  # no refresh token in the answer
    with mock.patch("requests.post", post):
        assert social.revoke_apple("code-1") is False
