"""One profile page: the equipment level, the sections of the person answer, the cards for a coach and photos by owner.
specs/design/one-profile.md"""

import pytest

from core.models import Profile
from core.tests.test_friends import befriend, born, session, show
from equipment.tests.test_equipment import BOW
from privacy.tests.test_media import give


def gear_level(user, level):
    Profile.objects.filter(user=user).update(equipment_visibility=level)


def bows(client, owner):
    return [b["owner"] for b in client.get("/api/bows/", {"owner": owner.pk}).data]


@pytest.fixture
def bow(club, client_for):
    res = client_for(club["archer1"]).post("/api/bows/", BOW, format="json")
    assert res.status_code == 201
    return res.data


# --- the equipment level ---------------------------------------------------------------------------------------------


def test_the_coaches_level_shows_the_equipment_to_coaches_only(club, client_for, bow):
    me = club["archer1"]
    assert client_for(me).get("/api/me/").data["profile"]["equipment_visibility"] == "coaches"
    assert bows(client_for(club["coach"]), me) == [me.pk]
    assert bows(client_for(club["archer2"]), me) == []
    assert client_for(club["archer2"]).get(f"/api/bows/{bow['id']}/").status_code == 404


def test_each_level_reaches_its_people(club, client_for, bow):
    me, mate, stranger = club["archer1"], club["archer2"], club["b_archer"]
    gear_level(me, "team")
    assert bows(client_for(mate), me) == [me.pk] and bows(client_for(stranger), me) == []
    befriend(me, stranger)
    assert bows(client_for(stranger), me) == []
    gear_level(me, "friends")
    assert bows(client_for(stranger), me) == [me.pk] and bows(client_for(mate), me) == [me.pk]


def test_everyone_needs_a_name_shown_to_everyone_and_an_adult(club, client_for, bow):
    me, stranger = club["archer1"], club["b_archer"]
    gear_level(me, "everyone")
    assert bows(client_for(stranger), me) == []
    show(me, "everyone")
    assert bows(client_for(stranger), me) == [me.pk]
    born(me, 15)
    assert bows(client_for(stranger), me) == []


def test_only_the_owner_changes_it(club, client_for, bow):
    gear_level(club["archer1"], "team")
    res = client_for(club["archer2"]).patch(f"/api/bows/{bow['id']}/", {"draw_weight": "40.0"}, format="json")
    assert res.status_code == 403


def test_the_setting_takes_the_scale_and_caps_minors(club, client_for):
    c = client_for(club["archer1"])
    for level in ("me", "team", "friends", "everyone", "coaches"):
        assert c.patch("/api/me/", {"profile": {"equipment_visibility": level}}, format="json").status_code == 200
    born(club["archer1"], 15)
    assert c.patch("/api/me/", {"profile": {"equipment_visibility": "everyone"}}, format="json").status_code == 400
    assert c.patch("/api/me/", {"profile": {"equipment_visibility": "friends"}}, format="json").status_code == 200


def test_the_shared_session_page_shows_the_equipment_by_the_level(club, client_for):
    me = club["archer1"]
    c = client_for(me)
    bow = c.post("/api/bows/", BOW, format="json").data
    setup = c.post("/api/setups/", {"bow_revision": bow["revision"]}, format="json").data
    s = session(me, "team")
    s.setup_id = setup["id"]
    s.save()
    mate = client_for(club["archer2"])
    assert mate.get(f"/api/sessions/{s.pk}/").data["setup"] is None
    gear_level(me, "team")
    page = mate.get(f"/api/sessions/{s.pk}/").data
    assert page["setup"] == setup["id"] and page["setup_info"] and page["notes"] == ""


# --- the person answer and the cards ---------------------------------------------------------------------------------


def test_the_person_answer_says_which_sections(club, client_for):
    me = club["archer1"]
    coach = client_for(club["coach"]).get(f"/api/people/{me.pk}/").data
    assert coach["coach_view"] is True and coach["equipment"] is True
    mate = client_for(club["archer2"]).get(f"/api/people/{me.pk}/").data
    assert mate["coach_view"] is False and mate["equipment"] is False
    gear_level(me, "team")
    assert client_for(club["archer2"]).get(f"/api/people/{me.pk}/").data["equipment"] is True


def test_a_coach_gets_the_coach_read_in_the_cards(club, client_for):
    me = club["archer1"]
    levels = {level: session(me, level) for level in ("me", "coaches", "team")}
    cards = {r["id"] for r in client_for(club["coach"]).get(f"/api/people/{me.pk}/sessions/").data["results"]}
    assert cards == {str(levels["coaches"].pk), str(levels["team"].pk)}
    mate = {r["id"] for r in client_for(club["archer2"]).get(f"/api/people/{me.pk}/sessions/").data["results"]}
    assert mate == {str(levels["team"].pk)}


def test_photos_of_a_person_include_their_public_sessions(club, client_for):
    me = club["archer1"]
    show(me, "everyone")
    pic = give(me, "photo", session=session(me, "everyone"))
    give(me, "photo")  # in no session: only the owner and coaches
    c = client_for(club["b_archer"])
    assert [x["id"] for x in c.get("/api/media/", {"owner": me.pk}).data] == [str(pic.pk)]
    assert c.get("/api/media/").data == []
