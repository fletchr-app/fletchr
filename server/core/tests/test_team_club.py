"""The team's club (#229, part 2): set by an admin, its archers get a membership row with it; a change of the club asks
which archers move along, and tells those who did."""

import pytest
from django.contrib.admin.sites import AdminSite

from core import clubs
from core.admin import ClubAdmin
from core.models import MAX_AFFILIATIONS, Affiliation, Club, Invite, Role, Team
from core.tests.test_clubs import make_club
from push.models import Device
from push.tests.test_push import firebase, push_at_once  # noqa: F401 (fixtures)


def team_url(club):
    return f"/api/teams/{club['a'].pk}/"


def holders_url(club):
    return f"/api/teams/{club['a'].pk}/club-holders/"


def clubs_of(user):
    return list(Affiliation.objects.filter(user=user).values_list("association", "club__name", "licence_number"))


def set_club(client, club, club_id, move=()):
    return client.patch(team_url(club), {"club_id": club_id, "move": list(move)}, format="json")


@pytest.fixture
def bsv():
    return make_club("BSV Göttingen", associations=["dsb-ns"])


@pytest.fixture
def weende():
    return make_club("SV Weende", associations=["dsb-ns", "dfbv"])


# --- setting the club ----------------------------------------------------------------------------


def test_only_an_admin_sets_the_club_and_the_team_shows_it(client_for, club, bsv):
    assert set_club(client_for(club["coach"]), club, bsv.pk).status_code == 403
    res = set_club(client_for(club["admin"]), club, bsv.pk)
    assert res.status_code == 200, res.data
    assert res.data["club"]["name"] == "BSV Göttingen"
    assert client_for(club["archer1"]).get(team_url(club)).data["club"]["name"] == "BSV Göttingen"
    assert client_for(club["archer1"]).get("/api/teams/").data[0]["club"]["id"] == bsv.pk


def test_the_first_club_gives_every_archer_a_row_with_the_clubs_association(client_for, club, bsv):
    Affiliation.objects.create(user=club["archer2"], association="dsb-ns", club=bsv, licence_number="NS-1")
    set_club(client_for(club["admin"]), club, bsv.pk)
    assert clubs_of(club["archer1"]) == [("dsb-ns", "BSV Göttingen", "")]
    assert clubs_of(club["archer2"]) == [("dsb-ns", "BSV Göttingen", "NS-1")]  # had one: unchanged, no second
    assert clubs_of(club["coach"]) == [] and clubs_of(club["admin"]) == []  # archers only


def test_a_club_with_several_associations_gives_a_row_without_one_at_the_end(client_for, club, weende):
    Affiliation.objects.create(user=club["archer1"], position=0, association="dfbv")
    set_club(client_for(club["admin"]), club, weende.pk)
    assert clubs_of(club["archer1"]) == [("dfbv", None, ""), ("", "SV Weende", "")]


def test_no_row_beyond_the_limit(client_for, club, bsv):
    for i in range(MAX_AFFILIATIONS):
        Affiliation.objects.create(user=club["archer1"], position=i, association="dfbv", club=make_club(f"Club {i}"))
    set_club(client_for(club["admin"]), club, bsv.pk)
    assert Affiliation.objects.filter(user=club["archer1"]).count() == MAX_AFFILIATIONS


def test_a_club_the_admin_cannot_find_is_refused(client_for, club):
    other = make_club("SV Geheim", confirmed=False, by=club["b_archer"])
    res = set_club(client_for(club["admin"]), club, other.pk)
    assert res.status_code == 400 and "club_id" in res.data
    assert set_club(client_for(club["admin"]), club, 999999).status_code == 400


def test_the_teams_club_stays_choosable_after_somebody_else_set_it(client_for, club):
    hidden = make_club("SV Geheim", confirmed=False, by=club["b_archer"])
    Team.objects.filter(pk=club["a"].pk).update(club=hidden)
    res = client_for(club["admin"]).patch(team_url(club), {"club_id": hidden.pk, "name": "Team A2"}, format="json")
    assert res.status_code == 200, res.data


def test_taking_the_club_away_changes_no_row(client_for, club, bsv):
    set_club(client_for(club["admin"]), club, bsv.pk)
    res = set_club(client_for(club["admin"]), club, None)
    assert res.status_code == 200 and res.data["club"] is None
    assert clubs_of(club["archer1"]) == [("dsb-ns", "BSV Göttingen", "")]


def test_renaming_alone_leaves_the_club(client_for, club, bsv):
    set_club(client_for(club["admin"]), club, bsv.pk)
    res = client_for(club["admin"]).patch(team_url(club), {"name": "Neu"}, format="json")
    assert res.status_code == 200 and res.data["club"]["id"] == bsv.pk


# --- joining -------------------------------------------------------------------------------------


def test_an_archer_joining_with_a_code_gets_the_row_a_coach_does_not(client_for, club, bsv, make_user):
    Team.objects.filter(pk=club["a"].pk).update(club=bsv)
    archer, coach = make_user("new-archer@a.test"), make_user("new-coach@a.test")
    for who, role in ((archer, Role.ARCHER), (coach, Role.COACH)):
        code = Invite.objects.create(team=club["a"], role=role, created_by=club["admin"]).code
        assert client_for(who).post("/api/invites/redeem/", {"invite_code": code}, format="json").status_code in (200, 201)
    assert clubs_of(archer) == [("dsb-ns", "BSV Göttingen", "")]
    assert clubs_of(coach) == []


def test_an_archer_without_an_account_gets_the_row(client_for, club, bsv):
    Team.objects.filter(pk=club["a"].pk).update(club=bsv)
    res = client_for(club["coach"]).post(f"/api/teams/{club['a'].pk}/archers/", {"name": "Kim"}, format="json")
    assert res.status_code == 201
    assert Affiliation.objects.filter(user_id=res.data["user_id"], club=bsv).exists()


# --- changing the club ---------------------------------------------------------------------------


@pytest.fixture
def team_with_bsv(client_for, club, bsv):
    set_club(client_for(club["admin"]), club, bsv.pk)
    return club


def test_the_holders_are_the_archers_with_the_old_club_not_those_whose_other_team_keeps_it(client_for, team_with_bsv, bsv, join):
    club = team_with_bsv
    assert client_for(club["coach"]).get(holders_url(club)).status_code == 403
    ids = lambda: sorted(h["id"] for h in client_for(club["admin"]).get(holders_url(club)).data)  # noqa: E731
    assert ids() == sorted([club["archer1"].pk, club["archer2"].pk])
    join(club["archer2"], club["b"], Role.ARCHER)
    Team.objects.filter(pk=club["b"].pk).update(club=bsv)
    assert ids() == [club["archer1"].pk]
    Affiliation.objects.filter(user=club["archer1"]).delete()
    assert ids() == []


def test_a_change_moves_the_chosen_rows_keeps_the_association_and_tells_them(client_for, team_with_bsv, bsv, firebase):
    club = team_with_bsv
    Affiliation.objects.filter(user=club["archer1"]).update(licence_number="NS-4711")
    Device.objects.create(user=club["archer1"], token="t1", app_id="de.fletchr.app", language="en")
    Device.objects.create(user=club["archer2"], token="t2", app_id="de.fletchr.app", language="en")
    weende = make_club("SV Weende", associations=["dfbv"])
    res = set_club(client_for(club["admin"]), club, weende.pk, move=[club["archer1"].pk, club["b_archer"].pk])
    assert res.status_code == 200, res.data
    assert clubs_of(club["archer1"]) == [("dsb-ns", "SV Weende", "NS-4711")]  # the association stays
    assert clubs_of(club["archer2"]) == [("dsb-ns", "BSV Göttingen", "")]  # not ticked: unchanged, no new row
    assert clubs_of(club["b_archer"]) == []  # not a holder: ignored
    assert [(m["token"], m["data"]["type"], m["data"]["team"]) for m in firebase.sent] == [("t1", "club", str(club["a"].pk))]


def test_a_moved_row_that_would_be_a_double_goes(client_for, team_with_bsv):
    club = team_with_bsv
    weende = make_club("SV Weende")
    Affiliation.objects.create(user=club["archer1"], position=5, association="dsb-ns", club=weende, licence_number="X")
    set_club(client_for(club["admin"]), club, weende.pk, move=[club["archer1"].pk])
    assert clubs_of(club["archer1"]) == [("dsb-ns", "SV Weende", "X")]


# --- the admin -----------------------------------------------------------------------------------


def test_merging_moves_the_teams_and_sends_nothing(club, bsv, firebase):
    typo = make_club("BSV Gottingen", confirmed=False)
    Team.objects.filter(pk=club["a"].pk).update(club=typo)
    Device.objects.create(user=club["archer1"], token="t1", app_id="de.fletchr.app", language="en")
    clubs.merge(bsv, [typo])
    assert Team.objects.get(pk=club["a"].pk).club == bsv
    assert firebase.sent == []


def test_a_confirmed_club_of_a_team_is_not_deleted_in_the_admin(club, bsv, rf):
    Team.objects.filter(pk=club["a"].pk).update(club=bsv)
    admin = ClubAdmin(Club, AdminSite())
    assert admin.has_delete_permission(rf.get("/"), bsv) is False


def test_deleting_a_club_leaves_the_team_without_one(club):
    gone = make_club("SV Weg", confirmed=False)
    Team.objects.filter(pk=club["a"].pk).update(club=gone)
    gone.delete()
    assert Team.objects.get(pk=club["a"].pk).club is None
