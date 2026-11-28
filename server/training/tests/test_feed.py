"""The feed and the second, narrower read for teammates (specs/design/feed.md). A session at level `team` reaches the
feed, its page and its clips, and nothing else: no statistics, notes, lists or writes."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from core.models import TeamMember
from media.models import Media
from privacy.tests.test_media import give
from training.models import TrainingEvent, TrainingSession
from training.tests.test_visibility import add_session, note

PRIVATE = {"weather": "rain", "physical_rating": 2, "mental_rating": 3, "goals": "Anchor", "notes": "Felt tired"}


@pytest.fixture
def world(club):
    owner, coach, team = club["archer1"], club["coach"], club["a"]
    now = timezone.now()
    event = TrainingEvent.objects.create(id=uuid.uuid4(), team=team, name="Squad", start=now - timedelta(hours=3), end=now, time_zone="UTC")
    p, s = add_session(owner, "me", "P", event), add_session(owner, "coaches", "S", event)
    t = add_session(owner, "team", "S", event)
    TrainingSession.objects.filter(pk=t.pk).update(title="Evening", description="Calm", **PRIVATE)
    clip = give(owner, "photo", session=t, note="my caption")
    loose = give(owner, "photo")  # in no session: never shared with the team
    n = note(coach, owner, team, "nT", session=t)
    return {"club": club, "P": p, "S": s, "T": t, "clip": clip, "loose": loose, "note": n}


def feed_ids(client):
    return [row["id"] for row in client.get("/api/feed/").data["results"]]


# --- who is in the feed ---------------------------------------------------------------------------------------------


def test_a_teammate_sees_only_the_team_session(world, client_for):
    assert feed_ids(client_for(world["club"]["archer2"])) == [str(world["T"].pk)]


def test_the_coach_sees_the_team_session_in_the_feed_as_a_team_member(world, client_for):
    assert feed_ids(client_for(world["club"]["coach"])) == [str(world["T"].pk)]


@pytest.mark.parametrize("viewer", ["archer1", "b_archer", "b_admin"])
def test_the_owner_and_strangers_get_nothing(world, client_for, viewer):
    assert feed_ids(client_for(world["club"][viewer])) == []


def test_an_owner_who_hides_their_name_from_the_team_is_left_out(world, client_for):
    profile = world["club"]["archer1"].profile
    profile.visibility = "coaches"
    profile.save()
    assert feed_ids(client_for(world["club"]["archer2"])) == []


def test_a_profile_without_an_account_never_shares(world, client_for, club):
    owner = world["club"]["archer1"]
    owner.is_managed = True
    owner.save()
    assert feed_ids(client_for(club["archer2"])) == []


def test_a_session_made_private_leaves_the_feed(world, client_for):
    TrainingSession.objects.filter(pk=world["T"].pk).update(visibility="coaches")
    assert feed_ids(client_for(world["club"]["archer2"])) == []


def test_leaving_the_team_ends_it(world, client_for):
    TeamMember.objects.filter(user=world["club"]["archer2"]).delete()
    assert feed_ids(client_for(world["club"]["archer2"])) == []


def test_the_feed_row_carries_the_card_and_nothing_private(world, client_for):
    [row] = client_for(world["club"]["archer2"]).get("/api/feed/").data["results"]
    assert (row["title"], row["description"], row["owner"]) == ("Evening", "Calm", world["club"]["archer1"].pk)
    assert len(row["ends"]) == 1 and len(row["ends"][0]["shots"]) == 6
    assert row["volume_arrows"] == 11
    assert not set(PRIVATE) & set(row) and "setup" not in row


def test_newest_first_with_a_cursor(world, client_for):
    owner = world["club"]["archer1"]
    older = [add_session(owner, "team", "S", None) for _ in range(3)]
    for i, s in enumerate(older):
        TrainingSession.objects.filter(pk=s.pk).update(started_at=timezone.now() - timedelta(days=i + 1))
    c = client_for(world["club"]["archer2"])
    first = c.get("/api/feed/", {"limit": 2}).data
    second = c.get(first["next"]).data
    ids = [r["id"] for r in first["results"] + second["results"]]
    assert ids == [str(world["T"].pk)] + [str(s.pk) for s in older]


# --- the page of a shared session ------------------------------------------------------------------------------------


def test_a_teammate_opens_the_page_without_what_the_archer_wrote_for_coaches(world, client_for):
    res = client_for(world["club"]["archer2"]).get(f"/api/sessions/{world['T'].pk}/")
    assert res.status_code == 200
    assert (res.data["weather"], res.data["physical_rating"], res.data["mental_rating"], res.data["goals"], res.data["notes"]) == ("", None, None, "", "")
    assert res.data["setup_info"] is None and res.data["title"] == "Evening" and len(res.data["ends"]) == 1


def test_the_coach_still_gets_everything(world, client_for):
    res = client_for(world["club"]["coach"]).get(f"/api/sessions/{world['T'].pk}/")
    assert res.data["notes"] == "Felt tired" and res.data["physical_rating"] == 2


@pytest.mark.parametrize("label", ["P", "S"])
def test_a_teammate_cannot_open_narrower_sessions(world, client_for, label):
    assert client_for(world["club"]["archer2"]).get(f"/api/sessions/{world[label].pk}/").status_code == 404


def test_a_teammate_cannot_write(world, client_for):
    c, sid = client_for(world["club"]["archer2"]), world["T"].pk
    assert c.put(f"/api/sessions/{sid}/", {"started_at": "2026-10-18T09:00:00Z"}, format="json").status_code == 404
    assert c.put(f"/api/sessions/{sid}/ends/{uuid.uuid4()}/", {}, format="json").status_code == 404
    assert c.put(f"/api/sessions/{sid}/volume/{uuid.uuid4()}/", {}, format="json").status_code == 404


# --- clips -----------------------------------------------------------------------------------------------------------


def test_a_teammate_sees_the_clips_of_the_session_without_their_caption(world, client_for):
    c, clip = client_for(world["club"]["archer2"]), world["clip"]
    listed = {x["id"]: x for x in c.get("/api/media/", {"session": str(world["T"].pk)}).data}
    assert set(listed) == {str(clip.pk)} and listed[str(clip.pk)]["note"] == ""
    assert c.get(f"/api/media/{clip.pk}/").status_code == 200
    assert c.get(f"/api/media/{clip.pk}/file/").status_code == 200
    assert c.get(f"/api/media/{clip.pk}/thumbnail/").status_code == 200
    assert c.put(f"/api/media/{clip.pk}/", {"note": "x"}).status_code == 404


def test_the_owner_keeps_the_caption(world, client_for):
    assert client_for(world["club"]["archer1"]).get(f"/api/media/{world['clip'].pk}/").data["note"] == "my caption"


def test_a_clip_in_no_session_is_not_shared(world, client_for):
    c = client_for(world["club"]["archer2"])
    assert c.get(f"/api/media/{world['loose'].pk}/").status_code == 404
    assert str(world["loose"].pk) not in {x["id"] for x in c.get("/api/media/").data}


@pytest.mark.parametrize("kind", ["photo", "video"])
def test_clips_of_an_archer_under_18_without_consent_stay_hidden(world, client_for, kind):
    owner = world["club"]["archer1"]
    owner.profile.date_of_birth = timezone.now().date().replace(year=timezone.now().year - 12)
    owner.profile.save()
    clip = give(owner, kind, session=world["T"])
    c = client_for(world["club"]["archer2"])
    assert c.get(f"/api/media/{clip.pk}/").status_code == 404
    assert c.get(f"/api/media/{world['clip'].pk}/").status_code == 404
    assert client_for(world["club"]["coach"]).get(f"/api/media/{clip.pk}/").status_code == 200


# --- nothing leaks into the coach reads ------------------------------------------------------------------------------


def test_the_team_session_is_in_no_other_read_of_a_teammate(world, client_for):
    c, owner, sid = client_for(world["club"]["archer2"]), world["club"]["archer1"], str(world["T"].pk)
    assert sid not in {x["id"] for x in c.get("/api/sessions/", {"owner": owner.pk}).data}
    assert c.get("/api/stats/", {"owner": owner.pk}).status_code in (403, 404) or not c.get("/api/stats/", {"owner": owner.pk}).data["scores"]
    positions = c.get("/api/stats/positions/", {"owner": owner.pk, "face": "wa-40", "distance_m": "18"})
    assert positions.status_code != 200 or positions.data["arrows"] == 0
    arrows = c.get("/api/stats/arrows/", {"owner": owner.pk})
    assert arrows.status_code != 200 or arrows.data == []
    assert c.get("/api/notes/", {"session": sid}).data == []
    assert c.get(f"/api/notes/{world['note'].pk}/").status_code == 404
    assert c.get(f"/api/teams/{world['club']['a'].pk}/overview/").status_code == 403


# --- the level is accepted, `everyone` not yet -----------------------------------------------------------------------


def test_team_is_accepted_and_everyone_refused(client_for, club):
    c = client_for(club["archer1"])
    assert c.put(f"/api/sessions/{uuid.uuid4()}/", {"started_at": "2026-10-18T09:00:00Z", "visibility": "team"}, format="json").status_code == 201
    res = c.put(f"/api/sessions/{uuid.uuid4()}/", {"started_at": "2026-10-18T09:00:00Z", "visibility": "everyone"}, format="json")
    assert res.status_code == 400 and "visibility" in res.data
    assert c.patch("/api/me/", {"profile": {"training_visibility": "team"}}, format="json").status_code == 200
    assert c.patch("/api/me/", {"profile": {"training_visibility": "everyone"}}, format="json").status_code == 400


def test_the_feed_needs_an_account(client_for, db):
    assert client_for().get("/api/feed/").status_code == 401


def test_media_counts_unchanged_for_a_teammate_without_team_sessions(world, client_for):
    Media.objects.filter(pk=world["clip"].pk).update(session=world["S"])
    assert client_for(world["club"]["archer2"]).get(f"/api/media/{world['clip'].pk}/").status_code == 404
