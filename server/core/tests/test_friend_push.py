"""Push for friend requests and acceptances (#180). specs/design/push-notifications.md, specs/design/friends.md"""

from datetime import timedelta

import pytest
from django.db import transaction

from core.tests.test_friends import show
from push import fcm
from push.models import Device, RequestNotice
from push.tests.test_push import FakeSession


@pytest.fixture(autouse=True)
def push_at_once(monkeypatch):
    monkeypatch.setattr(transaction, "on_commit", lambda function: function())


@pytest.fixture
def firebase(monkeypatch, settings, club):
    settings.FCM_CREDENTIALS = "/run/secrets/fcm.json"
    session = FakeSession()
    monkeypatch.setattr(fcm, "client", lambda: (session, "fletchr-test"))
    for who in ("archer1", "b_archer"):
        Device.objects.create(user=club[who], token=f"tok-{who}", app_id="de.fletchr.app", language="de")
        show(club[who], "everyone")
    return session


def ask(client, person):
    return client.post("/api/friends/requests/", {"user": person.pk}, format="json")


def sent(firebase):
    return [(m["token"], m["data"]["type"]) for m in firebase.sent]


def test_a_request_tells_the_person_asked_without_a_name(club, client_for, firebase):
    res = ask(client_for(club["archer1"]), club["b_archer"])
    assert res.status_code == 201
    assert sent(firebase) == [("tok-b_archer", "friend_request")]
    m = firebase.sent[0]
    assert m["notification"] == {"title": "Neue Freundschaftsanfrage", "body": "Tippe, um sie zu sehen."}
    assert m["data"]["request"] == str(res.data["request"]) and m["android"]["notification"]["channel_id"] == "friends"
    assert club["archer1"].profile.name not in str(m)


def test_accepting_tells_the_one_who_asked(club, client_for, firebase):
    request_id = ask(client_for(club["archer1"]), club["b_archer"]).data["request"]
    firebase.sent.clear()
    client_for(club["b_archer"]).post(f"/api/friends/requests/{request_id}/accept/")
    assert sent(firebase) == [("tok-archer1", "friend_accepted")]
    assert firebase.sent[0]["data"]["friend"] == str(club["b_archer"].pk)


def test_asking_back_counts_as_accepting(club, client_for, firebase):
    ask(client_for(club["archer1"]), club["b_archer"])
    firebase.sent.clear()
    assert ask(client_for(club["b_archer"]), club["archer1"]).status_code == 200
    assert sent(firebase) == [("tok-archer1", "friend_accepted")]


def test_declining_and_taking_back_tell_nobody(club, client_for, firebase):
    request_id = ask(client_for(club["archer1"]), club["b_archer"]).data["request"]
    firebase.sent.clear()
    client_for(club["b_archer"]).delete(f"/api/friends/requests/{request_id}/")
    assert firebase.sent == []


def test_asking_again_the_same_day_sends_no_second_push(club, client_for, firebase):
    me, other = client_for(club["archer1"]), client_for(club["b_archer"])
    for _ in range(2):
        request_id = ask(me, club["b_archer"]).data["request"]
        other.delete(f"/api/friends/requests/{request_id}/")
    assert sent(firebase) == [("tok-b_archer", "friend_request")]
    RequestNotice.objects.update(sent_at=RequestNotice.objects.get().sent_at - timedelta(days=1, minutes=1))
    ask(me, club["b_archer"])
    assert len(firebase.sent) == 2


def test_the_switch_turns_both_off(club, client_for, firebase):
    for who in ("archer1", "b_archer"):
        club[who].profile.push_friends = False
        club[who].profile.save()
    request_id = ask(client_for(club["archer1"]), club["b_archer"]).data["request"]
    client_for(club["b_archer"]).post(f"/api/friends/requests/{request_id}/accept/")
    assert firebase.sent == []
    c = client_for(club["archer1"])
    assert c.patch("/api/me/", {"profile": {"push_friends": True}}, format="json").status_code == 200
    assert c.get("/api/me/").data["profile"]["push_friends"] is True
