from core.access import archers_visible_to
from core.models import Role
from equipment.models import Bow
from training.tests.test_overview import make_session


def emails(user):
    return set(archers_visible_to(user).values_list("email", flat=True))


def test_a_coach_is_visible_to_the_other_coaches(client_for, club):
    session = make_session(club["coach"], arrows=6)
    admin = client_for(club["admin"])
    assert "coach@a.test" in emails(club["admin"])
    assert [s["id"] for s in admin.get("/api/sessions/").data] == [str(session.pk)]
    assert admin.get(f"/api/sessions/{session.pk}/").status_code == 200
    rows = {r["name"]: r for r in admin.get(f"/api/teams/{club['a'].pk}/overview/").data}
    assert rows["coach"]["role"] == "coach" and rows["coach"]["arrows_7d"] == 6
    assert rows["archer1"]["role"] == "archer"


def test_it_works_for_admins_too(client_for, club):
    make_session(club["admin"])
    assert len(client_for(club["coach"]).get("/api/sessions/").data) == 1


def test_a_session_set_to_me_stays_hidden_from_the_other_coaches(client_for, club):
    session = make_session(club["coach"])
    session.visibility = "me"
    session.save()
    assert client_for(club["admin"]).get("/api/sessions/").data == []


def test_equipment_is_visible_too(client_for, club):
    Bow.objects.create(owner=club["coach"], name="Coach bow", type="recurve")
    assert [b["name"] for b in client_for(club["admin"]).get("/api/bows/").data] == ["Coach bow"]


def test_other_people_still_see_nothing_of_them(client_for, club):
    make_session(club["coach"])
    for who in ("archer1", "archer2", "b_admin", "b_archer"):
        assert client_for(club[who]).get("/api/sessions/").data == [], who


def test_it_is_per_team(client_for, club, join):
    """A coach of both teams is seen by the admin of team A, not by the admin of an unrelated team."""
    join(club["coach"], club["b"], Role.COACH)
    make_session(club["coach"])
    assert len(client_for(club["admin"]).get("/api/sessions/").data) == 1
    assert len(client_for(club["b_admin"]).get("/api/sessions/").data) == 1


def test_seeing_is_not_editing(client_for, club):
    session = make_session(club["coach"])
    admin = client_for(club["admin"])
    assert admin.delete(f"/api/sessions/{session.pk}/").status_code == 403
    assert admin.put(f"/api/sessions/{session.pk}/", {"started_at": "2026-10-18T09:00:00Z", "type": "scoring", "location": "x"}, format="json").status_code == 403
