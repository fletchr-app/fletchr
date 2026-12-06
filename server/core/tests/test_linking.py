"""Linking sign-in methods to one account from Settings (ADR 0013)."""
import logging

import pytest

from core import social
from core.models import SocialIdentity, User

PASSWORD = "correct-horse-battery"
NEW = "a-better-password-9"


@pytest.fixture(autouse=True)
def providers_on(settings):
    settings.GOOGLE_CLIENT_IDS = ["web-client.apps.googleusercontent.com"]
    settings.APPLE_CLIENT_ID = "de.fletchr.app"


@pytest.fixture
def tokens(monkeypatch, db):
    """Fresh tokens: the string is the subject. Apple's verifier also wants the nonce "n"."""
    known = {}

    def google(token):
        if ("google", token) not in known:
            raise social.SocialError("invalid_token", "bad", 401)
        return known[("google", token)]

    def apple(token, nonce):
        if ("apple", token) not in known or nonce != "n":
            raise social.SocialError("invalid_token", "bad", 401)
        return known[("apple", token)]

    monkeypatch.setattr("core.social.verify_google", google)
    monkeypatch.setattr("core.social.verify_apple", apple)

    def make(provider, sub, email="x@gmail.test"):
        known[(provider, sub)] = social.Claims(sub=sub, email=email, email_verified=True, name="")
        return sub

    return make


@pytest.fixture
def google_user(make_user):
    user = make_user("g@gmail.test")
    user.set_unusable_password()
    user.save()
    SocialIdentity.objects.create(user=user, provider="google", subject="g-1")
    return user


def link(client, new, token, /, **proof):
    return client.post("/api/me/identities/", {**proof, "link": {"provider": new, "id_token": token, "nonce": "n"}}, format="json")


def remove(client, which, /, **proof):
    return client.post(f"/api/me/identities/{which}/remove/", proof, format="json")


def providers(user):
    return sorted(user.social_identities.values_list("provider", flat=True))


# --- linking -----------------------------------------------------------------------------------------


def test_a_password_account_links_google_and_then_signs_in_with_it(client_for, make_user, tokens, mailoutbox):
    user = make_user("me@x.test")
    res = link(client_for(user), "google", tokens("google", "g-me"), password=PASSWORD)
    assert res.status_code == 200 and res.data["sign_in_providers"] == ["google"] and res.data["has_password"] is True
    assert mailoutbox[-1].to == ["me@x.test"] and "Google" in mailoutbox[-1].body
    res = client_for().post("/api/auth/google/", {"id_token": "g-me"}, format="json")
    assert res.status_code == 200 and res.data["user"]["id"] == user.pk


def test_linking_needs_the_password(client_for, make_user, tokens):
    user = make_user("me@x.test")
    res = link(client_for(user), "google", tokens("google", "g-me"), password="wrong")
    assert res.status_code == 400 and "password" in res.data
    assert providers(user) == []


def test_a_bad_token_of_the_new_provider_is_refused(client_for, make_user, tokens):
    user = make_user("me@x.test")
    res = link(client_for(user), "google", "unknown", password=PASSWORD)
    assert res.status_code == 401 and res.data["code"] == "invalid_token"
    res = client_for(user).post("/api/me/identities/", {"password": PASSWORD, "link": {"provider": "apple", "id_token": tokens("apple", "a-1"), "nonce": "x"}}, format="json")
    assert res.status_code == 401
    assert providers(user) == []


def test_an_identity_of_another_account_is_refused_and_not_merged(client_for, make_user, google_user, tokens, caplog):
    user = make_user("me@x.test")
    with caplog.at_level(logging.INFO, logger="core"):
        res = link(client_for(user), "google", tokens("google", "g-1"), password=PASSWORD)
    assert res.status_code == 409 and res.data["code"] == "identity_taken"
    assert "identity taken" in caplog.text
    assert providers(user) == [] and providers(google_user) == ["google"]


def test_one_google_per_account(client_for, google_user, tokens):
    c = client_for(google_user)
    res = link(c, "google", tokens("google", "g-2"), id_token=tokens("google", "g-1"))
    assert res.status_code == 409 and res.data["code"] == "already_linked"
    res = link(c, "google", "g-1", id_token="g-1")  # the same one again
    assert res.status_code == 409 and res.data["code"] == "already_linked"


def test_a_google_account_links_apple_with_a_fresh_google_token(client_for, google_user, tokens):
    c = client_for(google_user)
    apple = tokens("apple", "a-1")
    assert link(c, "apple", apple, id_token="wrong").status_code == 400
    assert link(c, "apple", apple, provider="apple", id_token=apple, nonce="n").status_code == 400  # Apple is not on the account yet
    res = link(c, "apple", apple, id_token=tokens("google", "g-1"))
    assert res.status_code == 200 and res.data["sign_in_providers"] == ["apple", "google"]
    res = client_for().post("/api/auth/apple/", {"id_token": apple, "nonce": "n"}, format="json")
    assert res.status_code == 200 and res.data["user"]["id"] == google_user.pk


def test_a_provider_this_server_does_not_offer_cannot_be_linked(client_for, make_user, tokens, settings):
    settings.APPLE_CLIENT_ID = ""
    res = link(client_for(make_user("me@x.test")), "apple", tokens("apple", "a-1"), password=PASSWORD)
    assert res.status_code == 404


def test_linking_needs_a_login(client_for, tokens):
    assert link(client_for(), "google", tokens("google", "g-1"), password=PASSWORD).status_code == 401


# --- removing ----------------------------------------------------------------------------------------


def test_a_password_account_removes_google(client_for, make_user, mailoutbox):
    user = make_user("me@x.test")
    SocialIdentity.objects.create(user=user, provider="google", subject="g-me")
    assert remove(client_for(user), "google", password="wrong").status_code == 400
    res = remove(client_for(user), "google", password=PASSWORD)
    assert res.status_code == 200 and res.data["sign_in_providers"] == []
    assert "Google" in mailoutbox[-1].body


def test_the_last_way_in_cannot_be_removed(client_for, google_user, tokens):
    res = remove(client_for(google_user), "google", id_token=tokens("google", "g-1"))
    assert res.status_code == 409 and res.data["code"] == "last_method"
    assert providers(google_user) == ["google"]


def test_with_two_providers_one_can_go(client_for, google_user, tokens):
    SocialIdentity.objects.create(user=google_user, provider="apple", subject="a-1")
    res = remove(client_for(google_user), "google", provider="apple", id_token=tokens("apple", "a-1"), nonce="n")
    assert res.status_code == 200 and res.data["sign_in_providers"] == ["apple"]
    assert remove(client_for(google_user), "apple", provider="apple", id_token="a-1", nonce="n").data["code"] == "last_method"


def test_removing_what_is_not_there(client_for, make_user):
    c = client_for(make_user("me@x.test"))
    assert remove(c, "google", password=PASSWORD).status_code == 404
    assert remove(c, "facebook", password=PASSWORD).status_code == 404


# --- a first password ----------------------------------------------------------------------------------


def test_a_google_account_sets_a_password_and_signs_in_with_it(client_for, google_user, tokens, mailoutbox):
    c = client_for(google_user)
    assert c.post("/api/me/password/set/", {"new_password": NEW}, format="json").status_code == 400  # no proof
    assert c.post("/api/me/password/set/", {"new_password": "short", "id_token": tokens("google", "g-1")}, format="json").status_code == 400
    res = c.post("/api/me/password/set/", {"new_password": NEW, "id_token": "g-1"}, format="json")
    assert res.status_code == 200 and res.data["has_password"] is True and res.data["sign_in_providers"] == ["google"]
    assert mailoutbox[-1].to == ["g@gmail.test"]
    assert client_for().post("/api/token/", {"email": "g@gmail.test", "password": NEW}).status_code == 200
    res = c.post("/api/me/password/set/", {"new_password": "another-password-7", "password": NEW}, format="json")
    assert res.status_code == 400 and res.data["code"] == "password_set"


def test_a_password_account_cannot_set_one(client_for, make_user):
    res = client_for(make_user("me@x.test")).post("/api/me/password/set/", {"new_password": NEW, "password": PASSWORD}, format="json")
    assert res.status_code == 400 and res.data["code"] == "password_set"


def test_after_setting_a_password_google_can_go(client_for, google_user, tokens):
    c = client_for(google_user)
    c.post("/api/me/password/set/", {"new_password": NEW, "id_token": tokens("google", "g-1")}, format="json")
    res = remove(c, "google", password=NEW)
    assert res.status_code == 200 and res.data["sign_in_providers"] == []


# --- the email of a password-less account ---------------------------------------------------------------


def test_a_relay_address_can_be_replaced_with_a_fresh_apple_token(client_for, make_user, tokens, mailoutbox):
    user = make_user("abc@privaterelay.appleid.com")
    user.set_unusable_password()
    user.save()
    SocialIdentity.objects.create(user=user, provider="apple", subject="a-1")
    c = client_for(user)
    proof = {"provider": "apple", "id_token": tokens("apple", "a-1"), "nonce": "n"}
    assert c.post("/api/me/email/", {"new_email": "real@x.test"}, format="json").status_code == 400
    res = c.post("/api/me/email/", {**proof, "new_email": "real@x.test"}, format="json")
    assert res.status_code == 202 and mailoutbox[-1].to == ["real@x.test"]
    code = mailoutbox[-1].body.split("code: ")[1][:9]
    assert c.post("/api/me/email/confirm/", {"code": code}, format="json").data["email"] == "real@x.test"
    assert User.objects.get(pk=user.pk).email == "real@x.test"


# --- the messages at sign-in ------------------------------------------------------------------------------


def test_sign_in_points_to_settings_instead_of_the_admin(client_for, make_user, tokens, invite):
    make_user("taken@x.test")
    res = client_for().post("/api/auth/google/", {"id_token": tokens("google", "g-new", email="taken@x.test"), "invite_code": invite.code}, format="json")
    assert res.status_code == 409 and res.data["code"] == "email_taken" and "Settings" in res.data["detail"]
    res = client_for().post("/api/auth/google/", {"id_token": "g-new"}, format="json")
    assert res.status_code == 403 and res.data["code"] == "no_account" and "Settings" in res.data["detail"]
