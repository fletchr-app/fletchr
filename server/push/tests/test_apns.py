"""Push for iPhones through APNs (ADR 0012): the sender, the dispatch per platform and the registration. The HTTP client is replaced."""
import json

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.db import transaction

from push import apns, fcm
from push.models import Device
from push.tests.test_push import Answer, FakeSession, firebase, write_note  # noqa: F401  (fixtures and helpers)

IOS_TOKEN = "A1B2C3D4" * 8


class FakeHttp:
    """Stands for the HTTP/2 client to Apple: remembers what was sent, answers what the test says."""

    def __init__(self):
        self.sent = []  # (path, json, headers)
        self.answers = {}
        self.default = Answer()

    def post(self, path, json, headers):
        self.sent.append((path, json, headers))
        answer = self.answers.get(path.rsplit("/", 1)[-1], self.default)
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture(autouse=True)
def push_at_once(monkeypatch):
    monkeypatch.setattr(transaction, "on_commit", lambda function: function())


@pytest.fixture
def key_file(tmp_path):
    key = ec.generate_private_key(ec.SECP256R1())
    path = tmp_path / "apns.p8"
    path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return path, key.public_key()


@pytest.fixture
def settings_on(settings, key_file):
    settings.APNS_KEY_FILE = str(key_file[0])
    settings.APNS_KEY_ID = "KEYID12345"
    settings.APPLE_TEAM_ID = "TEAMID1234"
    settings.APPLE_CLIENT_ID = "de.fletchr.app"
    apns._client = None
    apns._provider = None
    yield settings
    apns._client = None
    apns._provider = None


@pytest.fixture
def apple(monkeypatch, settings_on):
    http = FakeHttp()
    monkeypatch.setattr(apns, "client", lambda: http)
    return http


@pytest.fixture
def iphone(club):
    return Device.objects.create(user=club["archer1"], token=IOS_TOKEN, platform=Device.IOS, app_id="de.fletchr.app", language="en")


@pytest.fixture
def api(client_for, club):
    return lambda who: client_for(club[who])


# --- switched on and off ---------------------------------------------------------------------------------


def test_without_a_key_apns_is_off(settings, api):
    settings.APNS_KEY_FILE = ""
    apns._client = None
    assert apns.available() is False
    assert api("archer1").get("/api/health/").data["apns"] is False
    assert api("archer1").put("/api/devices/", {"token": IOS_TOKEN, "platform": "ios"}, format="json").status_code == 404


def test_with_a_key_health_says_so(settings_on, api):
    assert apns.available() is True
    assert api("archer1").get("/api/health/").data["apns"] is True


def test_a_key_that_cannot_be_read_acts_as_off(settings_on, tmp_path):
    settings_on.APNS_KEY_FILE = str(tmp_path / "missing.p8")
    apns._client = None
    assert apns.available() is False


def test_fcm_and_apns_are_independent(settings_on, api, settings):
    settings.FCM_CREDENTIALS = ""
    assert api("archer1").get("/api/health/").data["push"] is False
    assert api("archer1").put("/api/devices/", {"token": "android-token"}, format="json").status_code == 404
    assert api("archer1").put("/api/devices/", {"token": IOS_TOKEN, "platform": "ios"}, format="json").status_code == 201


# --- the provider token --------------------------------------------------------------------------------------


def test_the_provider_token_is_signed_with_the_key_and_kept(settings_on, key_file):
    token = apns.provider_token()
    claims = jwt.decode(token, key_file[1], algorithms=["ES256"])
    assert claims["iss"] == "TEAMID1234"
    assert jwt.get_unverified_header(token)["kid"] == "KEYID12345"
    assert apns.provider_token() == token


def test_the_provider_token_is_made_again_after_fifty_minutes(settings_on, monkeypatch):
    first = apns.provider_token()
    token, made = apns._provider
    monkeypatch.setattr(apns, "_provider", (token, made - apns.TOKEN_LIFETIME_S - 1))
    monkeypatch.setattr(apns.time, "time", lambda: 2_000_000_000)  # a later `iat`, so the new token differs
    assert apns.provider_token() != first


# --- sending ------------------------------------------------------------------------------------------------------


def test_the_request_has_what_apple_wants(apple):
    assert apns.send(IOS_TOKEN, {"aps": {}}, collapse_id="note-5") == apns.OK
    path, body, headers = apple.sent[0]
    assert path == f"/3/device/{IOS_TOKEN}"
    assert headers["apns-topic"] == "de.fletchr.app" and headers["apns-push-type"] == "alert" and headers["apns-priority"] == "10"
    assert headers["authorization"].startswith("bearer ") and headers["apns-collapse-id"] == "note-5"
    assert int(headers["apns-expiration"]) > 0


@pytest.mark.parametrize(
    "answer",
    [Answer(410, {"reason": "Unregistered"}), Answer(400, {"reason": "BadDeviceToken"}), Answer(400, {"reason": "DeviceTokenNotForTopic"})],
    ids=["410", "bad token", "wrong topic"],
)
def test_a_token_that_can_never_work_is_gone(apple, answer):
    apple.default = answer
    assert apns.send(IOS_TOKEN, {}) == apns.GONE


@pytest.mark.parametrize(
    "answer",
    [RuntimeError("down"), TimeoutError("slow"), Answer(500, {"reason": "InternalServerError"}), Answer(403, {"reason": "InvalidProviderToken"}), Answer(400, {"reason": "PayloadEmpty"}), Answer(429, {"reason": "TooManyRequests"})],
    ids=["exception", "timeout", "500", "403", "400", "429"],
)
def test_other_failures_are_failed_and_never_raise(apple, answer):
    apple.default = answer
    assert apns.send(IOS_TOKEN, {}) == apns.FAILED


def test_a_refused_key_is_logged_as_an_error(apple, caplog):
    apple.default = Answer(403, {"reason": "InvalidProviderToken"})
    apns.send(IOS_TOKEN, {})
    assert any(r.levelname == "ERROR" and "InvalidProviderToken" in r.getMessage() for r in caplog.records)


# --- who gets what, per platform --------------------------------------------------------------------------------


def test_an_iphone_gets_the_note_in_apple_shape(api, club, apple, iphone):
    note = write_note(api, club).data
    assert len(apple.sent) == 1
    _, body, headers = apple.sent[0]
    assert body["aps"]["alert"] == {"title": "New note from your coach", "body": "Tap to read it."}
    assert body["type"] == "note" and body["note"] == str(note["id"]) and body["user"] == str(club["archer1"].pk)
    assert headers["apns-collapse-id"].startswith("note-")
    wire = json.dumps(body)
    assert "Secret words" not in wire and "coach@a.test" not in wire and "Team A" not in wire


def test_the_text_follows_the_language_of_the_iphone(api, club, apple, iphone):
    Device.objects.filter(pk=iphone.pk).update(language="de")
    write_note(api, club)
    assert apple.sent[0][1]["aps"]["alert"]["title"] == "Neue Notiz von deinem Trainer"


def test_an_android_phone_and_an_iphone_of_one_person_each_get_theirs(api, club, apple, iphone, settings, monkeypatch):
    settings.FCM_CREDENTIALS = "/run/secrets/fcm.json"
    firebase = FakeSession()
    monkeypatch.setattr(fcm, "client", lambda: (firebase, "fletchr-test"))
    Device.objects.create(user=club["archer1"], token="android-token", platform=Device.ANDROID)
    write_note(api, club)
    assert [m["token"] for m in firebase.sent] == ["android-token"]
    assert [p.rsplit("/", 1)[-1] for p, _, _ in apple.sent] == [IOS_TOKEN]


def test_an_iphone_is_skipped_but_kept_while_apns_is_off(api, club, settings, iphone, monkeypatch):
    settings.FCM_CREDENTIALS = "/run/secrets/fcm.json"
    monkeypatch.setattr(fcm, "client", lambda: (FakeSession(), "fletchr-test"))
    settings.APNS_KEY_FILE = ""
    apns._client = None
    assert write_note(api, club).status_code == 201
    assert Device.objects.filter(pk=iphone.pk).exists()


def test_a_token_apple_calls_gone_is_removed(api, club, apple, iphone):
    apple.answers[IOS_TOKEN] = Answer(410, {"reason": "Unregistered"})
    write_note(api, club)
    assert not Device.objects.filter(pk=iphone.pk).exists()


def test_a_failure_at_apple_does_not_stop_saving_and_keeps_the_phone(api, club, apple, iphone):
    apple.default = RuntimeError("down")
    assert write_note(api, club).status_code == 201
    assert Device.objects.filter(pk=iphone.pk).exists()


def test_a_person_who_turned_notes_off_gets_nothing_on_the_iphone_either(api, club, apple, iphone):
    club["archer1"].profile.push_notes = False
    club["archer1"].profile.save()
    write_note(api, club)
    assert apple.sent == []


# --- registration ---------------------------------------------------------------------------------------------


def test_registering_an_iphone(api, club, apple):
    res = api("archer1").put("/api/devices/", {"token": IOS_TOKEN, "platform": "ios", "app_id": "de.fletchr.app", "language": "de"}, format="json")
    assert res.status_code == 201
    device = Device.objects.get(token=IOS_TOKEN)
    assert (device.user, device.platform, device.language) == (club["archer1"], "ios", "de")


def test_an_old_app_sends_no_platform_and_is_android(api, club, firebase):
    api("archer1").put("/api/devices/", {"token": "t"}, format="json")
    assert Device.objects.get().platform == "android"


def test_an_unknown_platform_is_refused(api, club, apple, firebase):
    assert api("archer1").put("/api/devices/", {"token": IOS_TOKEN, "platform": "windows"}, format="json").status_code == 400


def test_removing_an_iphone(api, club, apple, iphone):
    assert api("archer1").delete("/api/devices/", {"token": IOS_TOKEN}, format="json").status_code == 204
    assert not Device.objects.exists()


def test_the_export_names_the_platform_but_not_the_token(client_for, club, iphone):
    from privacy.tests.test_export import doc

    (device,) = doc(client_for, club["archer1"])["devices"]
    assert device["platform"] == "ios" and IOS_TOKEN not in json.dumps(device)
