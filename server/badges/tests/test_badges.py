"""Badges coaches make and award (specs/design/checklists-and-badges.md, #194)."""

import pytest
from django.db import transaction

from badges.models import Badge, BadgeAward
from core.models import Role, User
from core.tests.test_friends import show
from push import fcm
from push.models import Device
from privacy.tests.test_delete_data import PASSWORD
from push.tests.test_push import FakeSession

LICENCE = {"name": "Platzreife", "description": "May shoot on their own", "icon": "ribbon", "color": "gold"}


def make_badge(client, team, **changes):
    res = client.post(f"/api/teams/{team.pk}/badges/", {**LICENCE, **changes}, format="json")
    assert res.status_code == 201, res.data
    return res.data


def award(client, badge, archer):
    return client.put(f"/api/badges/{badge['id']}/awards/{archer.pk}/")


@pytest.fixture
def licence(club, client_for):
    return make_badge(client_for(club["coach"]), club["a"])


# --- the badges of a team --------------------------------------------------------------------------------------------


def test_a_coach_makes_changes_and_deletes_a_badge(club, client_for, licence):
    coach = client_for(club["coach"])
    assert licence["name"] == "Platzreife" and licence["holders"] == [] and licence["team"] == club["a"].pk
    res = coach.put(f"/api/badges/{licence['id']}/", {**LICENCE, "name": "  Range licence ", "color": "teal"}, format="json")
    assert res.status_code == 200 and res.data["name"] == "Range licence" and res.data["color"] == "teal"
    assert coach.delete(f"/api/badges/{licence['id']}/").status_code == 204
    assert not Badge.objects.exists()


@pytest.mark.parametrize("change", [{"icon": "skull"}, {"color": "#ff0000"}, {"name": "  "}])
def test_icon_colour_and_name_are_checked(change, club, client_for):
    res = client_for(club["coach"]).post(f"/api/teams/{club['a'].pk}/badges/", {**LICENCE, **change}, format="json")
    assert res.status_code == 400


def test_every_member_reads_the_badges_only_coaches_change_them(club, client_for, licence):
    archer = client_for(club["archer1"])
    assert [b["id"] for b in archer.get(f"/api/teams/{club['a'].pk}/badges/").data] == [licence["id"]]
    assert archer.post(f"/api/teams/{club['a'].pk}/badges/", LICENCE, format="json").status_code == 403
    assert archer.put(f"/api/badges/{licence['id']}/", LICENCE, format="json").status_code == 403
    assert archer.delete(f"/api/badges/{licence['id']}/").status_code == 403


def test_another_team_sees_nothing(club, client_for, licence):
    other = client_for(club["b_admin"])
    assert other.get(f"/api/teams/{club['a'].pk}/badges/").status_code == 404
    assert other.put(f"/api/badges/{licence['id']}/", LICENCE, format="json").status_code == 404
    assert award(other, licence, club["b_archer"]).status_code == 404


# --- awarding --------------------------------------------------------------------------------------------------------


def test_a_coach_awards_and_takes_back(club, client_for, licence):
    coach = client_for(club["coach"])
    res = award(coach, licence, club["archer1"])
    assert res.status_code == 201 and res.data["holders"] == [club["archer1"].pk]
    first = BadgeAward.objects.get()
    assert first.awarded_by == club["coach"]
    assert award(client_for(club["admin"]), licence, club["archer1"]).status_code == 200  # repeated: the first award stays
    assert BadgeAward.objects.get().awarded_by == club["coach"]
    assert coach.delete(f"/api/badges/{licence['id']}/awards/{club['archer1'].pk}/").status_code == 204
    assert coach.delete(f"/api/badges/{licence['id']}/awards/{club['archer1'].pk}/").status_code == 204
    assert not BadgeAward.objects.exists()


def test_only_to_an_archer_of_the_team(club, client_for, licence):
    coach = client_for(club["coach"])
    assert award(coach, licence, club["b_archer"]).status_code == 403
    assert award(coach, licence, club["admin"]).status_code == 403  # a coach who does not shoot in the team
    assert award(client_for(club["archer2"]), licence, club["archer1"]).status_code == 403


def test_the_badges_a_coach_may_award_to_an_archer(club, client_for, licence):
    make_badge(client_for(club["b_admin"]), club["b"], name="Other team")
    coach = client_for(club["coach"])
    assert [b["name"] for b in coach.get(f"/api/people/{club['archer1'].pk}/awardable-badges/").data] == ["Platzreife"]
    assert coach.get(f"/api/people/{club['b_archer'].pk}/awardable-badges/").data == []
    assert client_for(club["archer2"]).get(f"/api/people/{club['archer1'].pk}/awardable-badges/").data == []


def test_a_profile_without_an_account_gets_badges(club, client_for, join, licence):
    kid = User.objects.create(email="kid@managed.test", is_managed=True, is_active=False)
    join(kid, club["a"], Role.ARCHER)
    assert award(client_for(club["coach"]), licence, kid).status_code == 201


def test_deleting_a_badge_takes_it_back(club, client_for, licence):
    coach = client_for(club["coach"])
    award(coach, licence, club["archer1"])
    coach.delete(f"/api/badges/{licence['id']}/")
    assert not BadgeAward.objects.exists()


# --- who sees them ---------------------------------------------------------------------------------------------------


def badges_on_profile(client, person):
    res = client.get(f"/api/people/{person.pk}/")
    return None if res.status_code == 404 else [b["name"] for b in res.data["badges"]]


def test_the_profile_shows_badges_to_whoever_opens_it(club, client_for, licence, make_user):
    award(client_for(club["coach"]), licence, club["archer1"])
    assert badges_on_profile(client_for(club["archer1"]), club["archer1"]) == ["Platzreife"]
    assert badges_on_profile(client_for(club["coach"]), club["archer1"]) == ["Platzreife"]
    stranger = client_for(make_user("stranger@x.test"))
    show(club["archer1"], "coaches")
    assert badges_on_profile(client_for(club["archer2"]), club["archer1"]) is None
    assert badges_on_profile(stranger, club["archer1"]) is None
    show(club["archer1"], "everyone")
    assert badges_on_profile(stranger, club["archer1"]) == ["Platzreife"]
    held = client_for(club["archer2"]).get(f"/api/people/{club['archer1'].pk}/").data["badges"][0]
    assert held["team_name"] == "Team A" and held["icon"] == "ribbon" and held["awarded_by_name"] == "coach"


def test_the_roster_and_the_member_list_show_badges(club, client_for, licence, django_assert_max_num_queries):
    coach = client_for(club["coach"])
    award(coach, licence, club["archer1"])
    roster = {m["user_id"]: [b["name"] for b in m["badges"]] for m in client_for(club["archer2"]).get(f"/api/teams/{club['a'].pk}/roster/").data}
    assert roster[club["archer1"].pk] == ["Platzreife"] and roster[club["archer2"].pk] == []
    members = coach.get(f"/api/teams/{club['a'].pk}/members/").data
    members = members["results"] if isinstance(members, dict) else members
    assert {m["user_id"]: len(m["badges"]) for m in members}[club["archer1"].pk] == 1
    overview = {r["user_id"]: [b["icon"] for b in r["badges"]] for r in coach.get(f"/api/teams/{club['a'].pk}/overview/").data}
    assert overview[club["archer1"].pk] == ["ribbon"] and overview[club["archer2"].pk] == []


# --- a checklist offers a badge ---------------------------------------------------------------------------------------


def test_a_checklist_offers_a_badge_of_its_own_team(club, client_for, licence):
    coach = client_for(club["coach"])
    body = {"name": "Course", "sections": [{"title": "One", "items": [{"title": "Line"}]}], "badge": licence["id"]}
    res = coach.post(f"/api/teams/{club['a'].pk}/checklist-templates/", body, format="json")
    assert res.status_code == 201 and res.data["badge"] == licence["id"]
    template = res.data
    # An app from before badges leaves the field out: the badge stays.
    res = coach.put(f"/api/checklist-templates/{template['id']}/", {"name": "Course", "sections": template["sections"]}, format="json")
    assert res.data["badge"] == licence["id"]
    other = make_badge(client_for(club["b_admin"]), club["b"])
    res = coach.put(f"/api/checklist-templates/{template['id']}/", {**body, "sections": template["sections"], "badge": other["id"]}, format="json")
    assert res.status_code == 400
    coach.delete(f"/api/badges/{licence['id']}/")
    assert coach.get(f"/api/checklist-templates/{template['id']}/").data["badge"] is None


# --- push ------------------------------------------------------------------------------------------------------------


@pytest.fixture
def firebase(monkeypatch, settings, club):
    monkeypatch.setattr(transaction, "on_commit", lambda function: function())
    settings.FCM_CREDENTIALS = "/run/secrets/fcm.json"
    session = FakeSession()
    monkeypatch.setattr(fcm, "client", lambda: (session, "fletchr-test"))
    Device.objects.create(user=club["archer1"], token="tok", app_id="de.fletchr.app", language="de")
    return session


def test_the_archer_hears_of_a_new_badge_once_without_its_name(club, client_for, licence, firebase):
    coach = client_for(club["coach"])
    award(coach, licence, club["archer1"])
    award(coach, licence, club["archer1"])
    assert len(firebase.sent) == 1
    m = firebase.sent[0]
    assert m["data"]["type"] == "badge" and m["data"]["badge"] == str(licence["id"])
    assert m["android"]["notification"]["channel_id"] == "badges"
    assert "Platzreife" not in str(m)


def test_the_switch_turns_it_off(club, client_for, licence, firebase):
    club["archer1"].profile.push_badges = False
    club["archer1"].profile.save()
    award(client_for(club["coach"]), licence, club["archer1"])
    assert firebase.sent == []


# --- export and transfer ---------------------------------------------------------------------------------------------


def test_the_export_has_the_badges(club, client_for, licence):
    award(client_for(club["coach"]), licence, club["archer1"])
    res = client_for(club["archer1"]).post("/api/me/export/", {"password": PASSWORD}, format="json")
    assert res.status_code == 200
    assert [(b["name"], b["team"], b["awarded_by"]) for b in res.json()["badges"]] == [("Platzreife", "Team A", "coach")]



def test_a_transfer_moves_the_awards(club, client_for, licence, make_user):
    from core.transfer import transfer_account

    award(client_for(club["coach"]), licence, club["archer1"])
    new = make_user("new@a.test")
    transfer_account(club["archer1"], new)
    assert list(BadgeAward.objects.values_list("archer__email", "awarded_by__email")) == [("new@a.test", "coach@a.test")]
