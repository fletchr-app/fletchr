"""Friends: search, requests, level `friends`, minors. specs/design/friends.md"""

import uuid
from datetime import date, timedelta

import pytest
from django.utils import timezone

from core.models import Friendship, Profile
from core.transfer import transfer_account
from training.models import Comment, TrainingSession


def born(user, years):
    today = timezone.localdate()
    Profile.objects.filter(user=user).update(date_of_birth=date(today.year - years, today.month, today.day) - timedelta(days=1))
    user.profile.refresh_from_db()


def show(user, level):
    Profile.objects.filter(user=user).update(visibility=level)
    user.profile.refresh_from_db()


def befriend(a, b):
    return Friendship.objects.create(from_user=a, to_user=b, accepted_at=timezone.now())


def session(owner, visibility):
    return TrainingSession.objects.create(id=uuid.uuid4(), owner=owner, started_at=timezone.now(), ended_at=timezone.now(), type="scoring", visibility=visibility)


def found(client, q):
    return [p["id"] for p in client.get("/api/people/", {"q": q}).data]


# --- search ----------------------------------------------------------------------------------------------------------


def test_a_stranger_is_found_only_when_they_show_their_name_to_everyone(club, client_for):
    me, other = club["archer1"], club["b_archer"]
    c = client_for(me)
    assert found(c, "archer@b") == [] and found(c, "archer") == [club["archer2"].pk]  # by name, the teammate is shown
    show(other, "everyone")
    assert other.pk in found(c, "archer")
    assert c.get("/api/people/", {"q": "a"}).data == []  # too short


def test_the_email_is_not_searched(club, client_for):
    show(club["b_archer"], "everyone")
    club["b_archer"].profile.name = "Robin"
    club["b_archer"].profile.save()
    assert found(client_for(club["archer1"]), "b.test") == []


def test_a_teammate_who_hides_their_name_is_not_found(club, client_for):
    show(club["archer2"], "coaches")
    assert club["archer2"].pk not in found(client_for(club["archer1"]), "archer")
    assert club["archer2"].pk in found(client_for(club["coach"]), "archer")  # the coach sees the name


@pytest.mark.parametrize("who", ["self", "managed", "inactive", "minor"])
def test_who_is_never_found_by_a_stranger(who, club, client_for, make_user):
    person = {"self": club["archer1"]}.get(who) or make_user(f"{who}@x.test", name=f"Robin {who}")
    show(person, "everyone")
    if who == "managed":
        type(person).objects.filter(pk=person.pk).update(is_managed=True)
    if who == "inactive":
        type(person).objects.filter(pk=person.pk).update(is_active=False)
    if who == "minor":
        born(person, 15)
    q = "archer1" if who == "self" else "Robin"
    assert found(client_for(club["archer1"]), q) == []


def test_a_minor_finds_only_people_of_their_teams(club, client_for):
    born(club["archer1"], 15)
    show(club["b_archer"], "everyone")
    c = client_for(club["archer1"])
    assert found(c, "archer") == [club["archer2"].pk]
    assert c.post("/api/friends/requests/", {"user": club["b_archer"].pk}).status_code == 404


def test_a_minor_cannot_be_found_by_everyone(club, client_for):
    born(club["archer1"], 15)
    res = client_for(club["archer1"]).patch("/api/me/", {"profile": {"visibility": "everyone"}}, format="json")
    assert res.status_code == 400 and "visibility" in res.data["profile"]


def test_a_minor_may_share_with_friends_but_not_wider(club, client_for):
    born(club["archer1"], 15)
    c = client_for(club["archer1"])
    assert c.patch("/api/me/", {"profile": {"training_visibility": "friends"}}, format="json").status_code == 200


def test_search_tells_where_you_stand(club, client_for):
    me, other = club["archer1"], club["archer2"]
    c = client_for(me)
    [row] = c.get("/api/people/", {"q": "archer2"}).data
    assert (row["state"], row["request"]) == ("none", None) and row["name"] == "archer2"
    f = Friendship.objects.create(from_user=me, to_user=other)
    assert c.get("/api/people/", {"q": "archer2"}).data[0]["state"] == "sent"
    [row] = client_for(other).get("/api/people/", {"q": "archer1"}).data
    assert (row["state"], row["request"]) == ("received", f.pk)


# --- requests --------------------------------------------------------------------------------------------------------


def test_ask_accept_and_list(club, client_for):
    me, other = club["archer1"], club["b_archer"]
    show(other, "everyone")
    res = client_for(me).post("/api/friends/requests/", {"user": other.pk})
    assert res.status_code == 201 and res.data["state"] == "sent"
    rid = res.data["request"]
    listed = client_for(other).get("/api/friends/").data
    assert [p["name"] for p in listed["received"]] == ["archer1"] and listed["friends"] == [] and listed["sent"] == []
    assert client_for(me).post(f"/api/friends/requests/{rid}/accept/").status_code == 404  # only the person asked
    res = client_for(other).post(f"/api/friends/requests/{rid}/accept/")
    assert res.status_code == 200 and res.data["state"] == "friend"
    assert [p["id"] for p in client_for(me).get("/api/friends/").data["friends"]] == [other.pk]


def test_asking_back_accepts(club, client_for):
    me, other = club["archer1"], club["archer2"]
    Friendship.objects.create(from_user=other, to_user=me)
    res = client_for(me).post("/api/friends/requests/", {"user": other.pk})
    assert res.status_code == 200 and res.data["state"] == "friend" and Friendship.objects.get().accepted_at


def test_twice_is_refused(club, client_for):
    c = client_for(club["archer1"])
    assert c.post("/api/friends/requests/", {"user": club["archer2"].pk}).status_code == 201
    assert c.post("/api/friends/requests/", {"user": club["archer2"].pk}).status_code == 400
    Friendship.objects.update(accepted_at=timezone.now())
    assert c.post("/api/friends/requests/", {"user": club["archer2"].pk}).status_code == 400
    assert Friendship.objects.count() == 1


def test_someone_not_found_gives_the_same_answer_as_nobody(club, client_for):
    c = client_for(club["archer1"])
    hidden = c.post("/api/friends/requests/", {"user": club["b_archer"].pk})
    nobody = c.post("/api/friends/requests/", {"user": 999999})
    assert hidden.status_code == nobody.status_code == 404 and hidden.data == nobody.data
    assert c.post("/api/friends/requests/", {"user": club["archer1"].pk}).status_code == 404


def test_decline_and_take_back(club, client_for):
    me, other = club["archer1"], club["archer2"]
    f = Friendship.objects.create(from_user=me, to_user=other)
    assert client_for(club["coach"]).delete(f"/api/friends/requests/{f.pk}/").status_code == 404
    assert client_for(other).delete(f"/api/friends/requests/{f.pk}/").status_code == 204
    f = Friendship.objects.create(from_user=me, to_user=other)
    assert client_for(me).delete(f"/api/friends/requests/{f.pk}/").status_code == 204
    befriend(me, other)
    assert client_for(me).delete(f"/api/friends/requests/{Friendship.objects.get().pk}/").status_code == 204  # ends it: test_blocking.py


def test_requests_are_throttled(club, client_for, monkeypatch):
    from rest_framework.throttling import ScopedRateThrottle

    monkeypatch.setitem(ScopedRateThrottle.THROTTLE_RATES, "friend_request", "1/day")
    c = client_for(club["archer1"])
    c.post("/api/friends/requests/", {"user": club["archer2"].pk})
    assert c.post("/api/friends/requests/", {"user": club["coach"].pk}).status_code == 429


# --- what a friend sees ----------------------------------------------------------------------------------------------


def feed_ids(client):
    return {row["id"] for row in client.get("/api/feed/").data["results"]}


def test_a_friend_sees_sessions_shared_with_friends_only(club, client_for):
    me, friend = club["archer1"], club["b_archer"]
    befriend(me, friend)
    shared = {level: session(me, level) for level in ("me", "coaches", "team", "friends")}
    c = client_for(friend)
    assert feed_ids(c) == {str(shared["friends"].pk)}
    assert c.get(f"/api/sessions/{shared['friends'].pk}/").status_code == 200
    assert c.get(f"/api/sessions/{shared['team'].pk}/").status_code == 404
    assert feed_ids(client_for(club["archer2"])) == {str(shared["team"].pk), str(shared["friends"].pk)}  # friends level includes the team


def test_a_friend_sees_the_name_whatever_the_profile_level(club, client_for):
    me, friend = club["archer1"], club["b_archer"]
    show(me, "me")
    befriend(me, friend)
    s = session(me, "friends")
    assert feed_ids(client_for(friend)) == {str(s.pk)}
    assert feed_ids(client_for(club["archer2"])) == set()  # the team does not see the name, so no card
    [row] = client_for(friend).get("/api/feed/").data["results"]
    assert row["owner_name"] == "archer1"


def test_a_friend_may_comment_and_the_name_shows(club, client_for):
    me, friend = club["archer1"], club["b_archer"]
    befriend(me, friend)
    s = session(me, "friends")
    assert client_for(friend).post(f"/api/sessions/{s.pk}/comments/", {"text": "Nice"}, format="json").status_code == 201
    assert client_for(friend).put(f"/api/sessions/{s.pk}/thumb/").status_code == 200
    [c] = client_for(me).get(f"/api/sessions/{s.pk}/comments/").data
    assert c["author_name"] == "archer"  # b_archer's name, from archer@b.test


def test_a_request_is_not_a_friendship(club, client_for):
    me, other = club["archer1"], club["b_archer"]
    Friendship.objects.create(from_user=me, to_user=other)
    session(me, "friends")
    assert feed_ids(client_for(other)) == set()


# --- data ------------------------------------------------------------------------------------------------------------


def test_transfer_moves_friendships_and_keeps_a_pair_once(club, make_user):
    source, target = make_user("old@x.test"), make_user("new@x.test")
    friend, both = club["archer1"], club["archer2"]
    befriend(source, friend)
    Friendship.objects.create(from_user=both, to_user=source, accepted_at=timezone.now())
    Friendship.objects.create(from_user=target, to_user=both)  # a request the target sent
    befriend(source, target)
    transfer_account(source, target)
    pairs = {(f.from_user_id, f.to_user_id, bool(f.accepted_at)) for f in Friendship.objects.all()}
    assert pairs == {(target.pk, friend.pk, True), (target.pk, both.pk, True)}


def test_deleting_an_account_deletes_its_friendships(club):
    befriend(club["archer1"], club["archer2"])
    club["archer1"].delete()
    assert not Friendship.objects.exists()


def test_the_export_has_friends(club, client_for):
    befriend(club["archer1"], club["archer2"])
    Friendship.objects.create(from_user=club["coach"], to_user=club["archer1"])
    rows = client_for(club["archer1"]).post("/api/me/export/", {"password": "correct-horse-battery"}, format="json").data["friends"]
    assert [(r["person"], r["asked_by"], r["accepted_at"] is not None) for r in rows] == [("archer2", "me", True), ("coach", "them", False)]
