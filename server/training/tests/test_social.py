"""Thumbs up and comments (specs/design/thumbs-comments.md): whoever sees a session may read, thumb and comment; the
author, the owner and the owner's coaches delete; the owner is told; it all follows the session's visibility."""

import pytest
from django.db import transaction

from privacy.services import delete_account
from privacy.tests.test_export import doc
from push.models import Device
from push.tests.test_push import FakeSession
from push import fcm
from training.merge import merge
from training.models import Comment, Thumb, TrainingSession


def add_session(owner, visibility, label):
    from datetime import timedelta
    import uuid
    from django.utils import timezone

    started = timezone.now() - timedelta(hours={"T": 1, "C": 2, "Q": 3, "O": 4}[label])
    return TrainingSession.objects.create(id=uuid.uuid4(), owner=owner, started_at=started, ended_at=started, type="scoring", visibility=visibility)


@pytest.fixture(autouse=True)
def push_at_once(monkeypatch):
    monkeypatch.setattr(transaction, "on_commit", lambda function: function())


@pytest.fixture
def firebase(monkeypatch, settings):
    settings.FCM_CREDENTIALS = "/run/secrets/fcm.json"
    session = FakeSession()
    monkeypatch.setattr(fcm, "client", lambda: (session, "fletchr-test"))
    return session


@pytest.fixture
def s(club):
    """archer1's sessions: T shared with the team, C for coaches only."""
    return {"T": add_session(club["archer1"], "team", "T"), "C": add_session(club["archer1"], "coaches", "C")}


def url(session, what):
    return f"/api/sessions/{session.pk}/{what}/"


def comment(client, session, text="Nice group"):
    return client.post(url(session, "comments"), {"text": text}, format="json")


# --- who may read, thumb and comment ---------------------------------------------------------------------------------


@pytest.mark.parametrize("who", ["archer1", "archer2", "coach", "admin"])
def test_everyone_who_sees_a_team_session_may_thumb_and_comment(club, client_for, s, who):
    c = client_for(club[who])
    assert c.put(url(s["T"], "thumb")).data == {"thumbs": 1, "mine": True}
    assert comment(c, s["T"]).status_code == 201
    assert [x["text"] for x in c.get(url(s["T"], "comments")).data] == ["Nice group"]


@pytest.mark.parametrize("who", ["b_archer", "b_admin"])
def test_strangers_get_404(club, client_for, s, who):
    c = client_for(club[who])
    assert c.put(url(s["T"], "thumb")).status_code == 404
    assert comment(c, s["T"]).status_code == 404
    assert c.get(url(s["T"], "comments")).status_code == 404
    assert c.get(url(s["T"], "thumbs")).status_code == 404


def test_a_teammate_cannot_reach_a_coaches_session_but_the_coach_can(club, client_for, s):
    assert client_for(club["archer2"]).put(url(s["C"], "thumb")).status_code == 404
    assert comment(client_for(club["archer2"]), s["C"]).status_code == 404
    assert comment(client_for(club["coach"]), s["C"]).status_code == 201


def test_taking_visibility_back_hides_thumbs_and_comments_from_teammates(club, client_for, s):
    comment(client_for(club["archer2"]), s["T"])
    TrainingSession.objects.filter(pk=s["T"].pk).update(visibility="coaches")
    assert client_for(club["archer2"]).get(url(s["T"], "comments")).status_code == 404
    assert len(client_for(club["archer1"]).get(url(s["T"], "comments")).data) == 1  # still stored


def test_a_thumb_is_one_per_person_and_can_be_taken_back(club, client_for, s):
    c = client_for(club["archer2"])
    c.put(url(s["T"], "thumb"))
    assert c.put(url(s["T"], "thumb")).data == {"thumbs": 1, "mine": True}
    client_for(club["coach"]).put(url(s["T"], "thumb"))
    assert c.delete(url(s["T"], "thumb")).data == {"thumbs": 1, "mine": False}
    assert c.delete(url(s["T"], "thumb")).data == {"thumbs": 1, "mine": False}


def test_who_gave_a_thumb_shows_names_and_hides_a_hidden_one(club, client_for, s):
    club["archer2"].profile.name = "Kim"
    club["archer2"].profile.visibility = "coaches"  # hides the name from the team
    club["archer2"].profile.save()
    club["coach"].profile.name = "Alex"
    club["coach"].profile.save()
    client_for(club["coach"]).put(url(s["T"], "thumb"))
    client_for(club["archer2"]).put(url(s["T"], "thumb"))
    third = client_for(club["admin"])  # a coach of archer2's team: sees the name
    assert third.get(url(s["T"], "thumbs")).data == {"thumbs": 2, "mine": False, "names": ["Alex", "Kim"], "can_react": True}
    owner = client_for(club["archer1"])  # a teammate of archer2: does not
    assert owner.get(url(s["T"], "thumbs")).data["names"] == ["Alex", "Team member"]
    assert client_for(club["coach"]).get(url(s["T"], "thumbs")).data["mine"] is True


def test_a_comment_is_trimmed_and_may_not_be_empty_or_too_long(club, client_for, s):
    c = client_for(club["archer2"])
    assert comment(c, s["T"], "  hi  ").data["text"] == "hi"
    assert comment(c, s["T"], "   ").status_code == 400
    assert comment(c, s["T"], "x" * 1001).status_code == 400


def test_comments_come_oldest_first_with_who_may_delete(club, client_for, s):
    comment(client_for(club["archer2"]), s["T"], "first")
    comment(client_for(club["coach"]), s["T"], "second")
    rows = client_for(club["archer2"]).get(url(s["T"], "comments")).data
    assert [(r["text"], r["mine"], r["can_delete"]) for r in rows] == [("first", True, True), ("second", False, False)]


# --- deleting ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("who", ["archer2", "archer1", "coach", "admin"])
def test_the_author_the_owner_and_the_owners_coaches_delete(club, client_for, s, who):
    cid = comment(client_for(club["archer2"]), s["T"]).data["id"]
    assert client_for(club[who]).delete(f"/api/comments/{cid}/").status_code == 204


def test_another_teammate_may_not_delete(club, client_for, s, make_user, join):
    third = make_user("archer3@a.test")
    join(third, club["a"], "archer")
    cid = comment(client_for(club["archer2"]), s["T"]).data["id"]
    assert client_for(third).delete(f"/api/comments/{cid}/").status_code == 403
    assert client_for(club["b_admin"]).delete(f"/api/comments/{cid}/").status_code == 404  # another team's admin


# --- cards -------------------------------------------------------------------------------------------------------------


def test_the_feed_carries_counts_and_the_latest_comment(club, client_for, s):
    client_for(club["coach"]).put(url(s["T"], "thumb"))
    comment(client_for(club["coach"]), s["T"], "older")
    comment(client_for(club["archer2"]), s["T"], "newest")
    row = client_for(club["archer2"]).get("/api/feed/").data["results"][0]
    assert row["social"]["thumbs"] == 1 and row["social"]["mine"] is False and row["social"]["comments"] == 2
    assert row["social"]["latest"]["text"] == "newest"


def test_the_feed_has_zeros_without_activity(club, client_for, s):
    row = client_for(club["archer2"]).get("/api/feed/").data["results"][0]
    assert row["social"] == {"thumbs": 0, "mine": False, "comments": 0, "latest": None}


def test_own_social_lists_only_own_sessions_with_activity(club, client_for, s):
    quiet = add_session(club["archer1"], "team", "Q")
    client_for(club["archer2"]).put(url(s["T"], "thumb"))
    rows = client_for(club["archer1"]).get("/api/me/social/").data
    assert [r["session"] for r in rows] == [s["T"].pk]
    assert rows[0]["thumbs"] == 1 and str(quiet.pk) not in str(rows)
    assert client_for(club["archer2"]).get("/api/me/social/").data == []


# --- push --------------------------------------------------------------------------------------------------------------


def test_the_owner_is_told_but_not_about_their_own_actions(club, client_for, s, firebase):
    Device.objects.create(user=club["archer1"], token="tok", app_id="de.fletchr.app", language="de")
    owner, mate = client_for(club["archer1"]), client_for(club["archer2"])
    owner.put(url(s["T"], "thumb"))
    comment(owner, s["T"])
    assert firebase.sent == []
    mate.put(url(s["T"], "thumb"))
    mate.put(url(s["T"], "thumb"))  # repeated: not told again
    comment(mate, s["T"])
    assert [m["data"]["type"] for m in firebase.sent] == ["thumb", "comment"]
    assert firebase.sent[0]["android"]["notification"]["tag"] == f"thumb-{s['T'].pk}"
    assert firebase.sent[0]["data"]["session"] == str(s["T"].pk)
    assert firebase.sent[1]["notification"]["title"] == "Neuer Kommentar zu deiner Einheit"


def test_the_switches_turn_each_push_off(club, client_for, s, firebase):
    Device.objects.create(user=club["archer1"], token="tok", app_id="de.fletchr.app", language="en")
    club["archer1"].profile.push_thumbs = False
    club["archer1"].profile.save()
    mate = client_for(club["archer2"])
    mate.put(url(s["T"], "thumb"))
    comment(mate, s["T"])
    assert [m["data"]["type"] for m in firebase.sent] == ["comment"]


def test_the_push_switches_are_in_the_profile(club, client_for):
    c = client_for(club["archer1"])
    assert c.patch("/api/me/", {"profile": {"push_comments": False}}, format="json").status_code == 200
    assert c.get("/api/me/").data["profile"]["push_comments"] is False
    assert c.get("/api/me/").data["profile"]["push_thumbs"] is True


# --- merging, export, deletion ----------------------------------------------------------------------------------------


def test_merging_moves_comments_and_counts_a_double_thumb_once(club, s):
    other = add_session(club["archer1"], "team", "O")
    Comment.objects.create(session=other, author=club["archer2"], text="on the loser")
    Thumb.objects.create(session=other, user=club["archer2"])
    Thumb.objects.create(session=s["T"], user=club["archer2"])
    Thumb.objects.create(session=other, user=club["coach"])
    merge(other, s["T"])
    assert Comment.objects.get().session_id == s["T"].pk
    assert sorted(Thumb.objects.filter(session=s["T"]).values_list("user__email", flat=True)) == ["archer2@a.test", "coach@a.test"]


def test_the_export_has_comments_and_thumbs_both_ways(club, client_for, s):
    comment(client_for(club["archer2"]), s["T"], "from a mate")
    client_for(club["archer2"]).put(url(s["T"], "thumb"))
    mine = doc(client_for, club["archer1"])
    assert [c["text"] for c in mine["comments_on_my_sessions"]] == ["from a mate"]
    assert len(mine["thumbs_on_my_sessions"]) == 1
    theirs = doc(client_for, club["archer2"])
    assert [c["text"] for c in theirs["comments_i_wrote"]] == ["from a mate"]
    assert len(theirs["thumbs_i_gave"]) == 1


def test_deleting_an_account_takes_its_comments_and_thumbs_along(club, client_for, s):
    comment(client_for(club["archer2"]), s["T"], "bye")
    client_for(club["archer2"]).put(url(s["T"], "thumb"))
    delete_account(club["archer2"])
    assert not Comment.objects.exists() and not Thumb.objects.exists()


def test_deleting_a_session_takes_its_comments_and_thumbs_along(club, client_for, s):
    comment(client_for(club["archer2"]), s["T"])
    client_for(club["archer2"]).put(url(s["T"], "thumb"))
    assert client_for(club["archer1"]).delete(f"/api/sessions/{s['T'].pk}/").status_code == 204
    assert not Comment.objects.exists() and not Thumb.objects.exists()
