"""The profile page of a person and level `everyone` (Alle). specs/design/person-profile.md"""

import pytest

from core.models import User
from core.tests.test_friends import befriend, born, session, show
from privacy.tests.test_media import give
from training.models import Comment


def opens(client, person):
    return client.get(f"/api/people/{person.pk}/").status_code


def cards(client, person):
    res = client.get(f"/api/people/{person.pk}/sessions/")
    assert res.status_code == 200, res.status_code
    return {r["visibility"] for r in res.data["results"]}


@pytest.fixture
def levels(club):
    """One session of archer1 at every level."""
    return {level: session(club["archer1"], level) for level in ("me", "coaches", "team", "friends", "everyone")}


# --- who opens a profile ---------------------------------------------------------------------------------------------


def test_a_stranger_opens_a_profile_only_when_it_shows_the_name_to_everyone(club, client_for):
    c = client_for(club["b_archer"])
    assert opens(c, club["archer1"]) == 404
    assert c.get(f"/api/people/{club['archer1'].pk}/sessions/").status_code == 404
    show(club["archer1"], "everyone")
    res = c.get(f"/api/people/{club['archer1'].pk}/")
    assert res.status_code == 200
    assert {k: res.data[k] for k in ("relation", "state", "can_ask", "coach_view")} == {"relation": None, "state": "none", "can_ask": True, "coach_view": False}


def test_a_teammate_who_hides_their_name_and_a_friend_who_does(club, client_for):
    show(club["archer1"], "coaches")
    assert opens(client_for(club["archer2"]), club["archer1"]) == 404
    befriend(club["archer1"], club["b_archer"])
    res = client_for(club["b_archer"]).get(f"/api/people/{club['archer1'].pk}/")
    assert res.status_code == 200 and res.data["relation"] == "friends" and res.data["state"] == "friend" and not res.data["can_ask"]


def test_the_coach_gets_the_coach_view_a_teammate_does_not(club, client_for):
    assert client_for(club["coach"]).get(f"/api/people/{club['archer1'].pk}/").data["coach_view"] is True
    res = client_for(club["archer2"]).get(f"/api/people/{club['archer1'].pk}/")
    assert res.data["relation"] == "team" and res.data["coach_view"] is False and res.data["can_ask"] is True
    assert client_for(club["archer1"]).get(f"/api/people/{club['archer1'].pk}/").data["relation"] == "me"


@pytest.mark.parametrize("who", ["minor", "inactive", "managed"])
def test_who_a_stranger_never_opens(who, club, client_for):
    person = club["archer1"]
    show(person, "everyone")  # e.g. set before a coach corrected the birth date
    if who == "minor":
        born(person, 15)
    else:
        User.objects.filter(pk=person.pk).update(**{"is_active" if who == "inactive" else "is_managed": who == "managed"})
    assert opens(client_for(club["b_archer"]), person) == 404


def test_the_coach_opens_a_profile_without_an_account_a_teammate_does_not(club, client_for):
    from core.models import Role, TeamMember

    kept = User.objects.create_managed("Kept by the coach")  # never active: nobody signs in as it
    TeamMember.objects.create(team=club["a"], user=kept, role=Role.ARCHER)
    res = client_for(club["coach"]).get(f"/api/people/{kept.pk}/")
    assert res.status_code == 200 and res.data["relation"] == "coaches" and res.data["coach_view"] is True
    assert res.data["can_ask"] is False and res.data["can_block"] is False
    assert client_for(club["coach"]).get(f"/api/people/{kept.pk}/sessions/").status_code == 200
    assert opens(client_for(club["archer2"]), kept) == 404


def test_the_coach_does_not_open_a_deactivated_account(club, client_for):
    User.objects.filter(pk=club["archer1"].pk).update(is_active=False)
    assert opens(client_for(club["coach"]), club["archer1"]) == 404


def test_a_minor_viewer_opens_an_adult_who_shows_their_name_to_everyone_but_cannot_ask(club, client_for):
    born(club["b_archer"], 15)
    show(club["archer1"], "everyone")
    res = client_for(club["b_archer"]).get(f"/api/people/{club['archer1'].pk}/")
    assert res.status_code == 200 and res.data["can_ask"] is False


# --- which sessions --------------------------------------------------------------------------------------------------


def test_each_relation_sees_its_levels_on_the_profile(club, client_for, levels):
    show(club["archer1"], "everyone")
    assert cards(client_for(club["b_archer"]), club["archer1"]) == {"everyone"}
    assert cards(client_for(club["archer2"]), club["archer1"]) == {"team", "friends", "everyone"}
    befriend(club["archer1"], club["b_archer"])
    assert cards(client_for(club["b_archer"]), club["archer1"]) == {"friends", "everyone"}


def test_everyone_with_a_profile_at_team_reaches_only_team_and_friends(club, client_for, levels):
    assert opens(client_for(club["b_archer"]), club["archer1"]) == 404
    assert client_for(club["b_archer"]).get(f"/api/sessions/{levels['everyone'].pk}/").status_code == 404
    assert cards(client_for(club["archer2"]), club["archer1"]) == {"team", "friends", "everyone"}


def test_a_public_session_is_not_in_the_feed_of_a_stranger(club, client_for, levels):
    show(club["archer1"], "everyone")
    assert client_for(club["b_archer"]).get("/api/feed/").data["results"] == []
    in_team_feed = {r["visibility"] for r in client_for(club["archer2"]).get("/api/feed/").data["results"]}
    assert in_team_feed == {"team", "friends", "everyone"}


def test_a_minors_session_at_everyone_is_not_public(club, client_for, levels):
    show(club["archer1"], "everyone")
    born(club["archer1"], 15)
    assert client_for(club["b_archer"]).get(f"/api/sessions/{levels['everyone'].pk}/").status_code == 404


# --- what a stranger does with a public session ----------------------------------------------------------------------


def test_a_stranger_reads_a_public_session_but_does_not_react(club, client_for, levels):
    show(club["archer1"], "everyone")
    s = levels["everyone"]
    s.notes = "Felt tired"
    s.save()
    Comment.objects.create(session=s, author=club["archer2"], text="Nice")
    c = client_for(club["b_archer"])
    page = c.get(f"/api/sessions/{s.pk}/")
    assert page.status_code == 200 and page.data["notes"] == ""
    assert [x["text"] for x in c.get(f"/api/sessions/{s.pk}/comments/").data] == ["Nice"]
    assert c.get(f"/api/sessions/{s.pk}/thumbs/").data["can_react"] is False
    assert client_for(club["archer2"]).get(f"/api/sessions/{s.pk}/thumbs/").data["can_react"] is True
    assert c.put(f"/api/sessions/{s.pk}/thumb/").status_code == 403
    assert c.post(f"/api/sessions/{s.pk}/comments/", {"text": "Hi"}, format="json").status_code == 403
    assert client_for(club["archer2"]).put(f"/api/sessions/{s.pk}/thumb/").status_code == 200
    assert c.get(f"/api/sessions/{levels['friends'].pk}/").status_code == 404


def test_the_comment_author_id_only_when_the_name_is_shown(club, client_for, levels):
    show(club["archer1"], "everyone")
    s = levels["everyone"]
    Comment.objects.create(session=s, author=club["archer2"], text="Nice")
    stranger = client_for(club["b_archer"]).get(f"/api/sessions/{s.pk}/comments/").data[0]
    assert stranger["author_id"] is None
    teammate = client_for(club["archer1"]).get(f"/api/sessions/{s.pk}/comments/").data[0]
    assert teammate["author_id"] == club["archer2"].pk


def test_photos_of_a_public_session_only_through_the_session(club, client_for, levels):
    show(club["archer1"], "everyone")
    pic = give(club["archer1"], "photo", session=levels["everyone"])
    c = client_for(club["b_archer"])
    assert [x["id"] for x in c.get("/api/media/", {"session": str(levels["everyone"].pk)}).data] == [str(pic.pk)]
    assert c.get("/api/media/").data == []
    assert c.get(f"/api/media/{pic.pk}/").status_code == 200
