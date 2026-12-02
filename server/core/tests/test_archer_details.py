"""Details for competitions (#228): memberships of associations, bow types, gender, draw length.
Seen by the person and the coaches of their teams only; written by the person, or by a coach for a profile without an account."""

from decimal import Decimal

import pytest

from core import associations, transfer
from core.models import Affiliation, Role, User
from core.tests.test_managed_archers import claim_code, create, managed, results  # noqa: F401 (fixture)
from privacy.tests.test_export import doc

ME = "/api/me/"
DETAILS = {
    "affiliations": [{"association": "dsb-ns", "licence_number": " 12-345 "}, {"association": "dfbv", "licence_number": ""}],
    "bow_types": ["recurve", "longbow"],
    "gender": "female",
    "draw_length": "27.5",
}


def give_details(user):
    p = user.profile
    p.bow_types, p.gender, p.draw_length = ["recurve"], "male", Decimal("28.0")
    p.save()
    Affiliation.objects.create(user=user, association="dsb-by", licence_number="B1")


def members(client, team):
    return {m["user_id"]: m for m in results(client.get(f"/api/teams/{team.pk}/members/"))}


# --- the list ---------------------------------------------------------------------------------


def test_the_list_has_the_state_associations_umbrellas_and_other():
    entries = associations.load()
    assert len([k for k in entries if k.startswith("dsb-")]) == 20
    assert {"dsb", "wa", "dfbv", "dbsv", "other"} <= set(entries)
    assert associations.umbrella("dsb-ns") == "dsb" and associations.umbrella("dfbv") == "dfbv" and associations.umbrella("nope") is None
    assert all(e["umbrella"] in entries for e in entries.values())


# --- the archer, for themselves ----------------------------------------------------------------


def test_the_archer_saves_and_reads_their_details(client_for, club):
    me = client_for(club["archer1"])
    res = me.patch(ME, {"profile": DETAILS}, format="json")
    assert res.status_code == 200, res.data
    got = me.get(ME).data["profile"]
    assert got["affiliations"] == [{"association": "dsb-ns", "club": None, "licence_number": "12-345"}, {"association": "dfbv", "club": None, "licence_number": ""}]
    assert (got["bow_types"], got["gender"], got["draw_length"]) == (["recurve", "longbow"], "female", "27.50")


def test_the_list_is_replaced_as_a_whole_and_other_fields_leave_it_alone(client_for, club):
    me = client_for(club["archer1"])
    me.patch(ME, {"profile": DETAILS}, format="json")
    me.patch(ME, {"profile": {"units": "imperial"}}, format="json")
    assert len(me.get(ME).data["profile"]["affiliations"]) == 2
    me.patch(ME, {"profile": {"affiliations": [{"association": "wa", "licence_number": "X"}]}}, format="json")
    assert me.get(ME).data["profile"]["affiliations"] == [{"association": "wa", "club": None, "licence_number": "X"}]
    me.patch(ME, {"profile": {"affiliations": []}}, format="json")
    assert not Affiliation.objects.filter(user=club["archer1"]).exists()


@pytest.mark.parametrize(
    "profile",
    [
        {"affiliations": [{"association": "dsb-xx", "licence_number": ""}]},
        {"affiliations": [{"association": "wa", "licence_number": "1"}, {"association": "wa", "licence_number": "2"}]},
        {"affiliations": [{"association": "other", "licence_number": "x" * 31}]},
        {"bow_types": ["crossbow"]},
        {"bow_types": ["recurve", "recurve"]},
        {"gender": "x"},
        {"draw_length": "-1"},
    ],
)
def test_wrong_details_are_refused(client_for, club, profile):
    res = client_for(club["archer1"]).patch(ME, {"profile": profile}, format="json")
    assert res.status_code == 400, res.data
    assert not Affiliation.objects.exists()


# --- who sees them -----------------------------------------------------------------------------


def test_coaches_see_an_archers_details_in_the_member_list_and_on_the_archer_screen(client_for, club):
    give_details(club["archer1"])
    row = members(client_for(club["coach"]), club["a"])[club["archer1"].pk]
    assert row["details"]["affiliations"] == [{"association": "dsb-by", "club": None, "licence_number": "B1"}]
    assert (row["details"]["gender"], row["details"]["draw_length"]) == ("male", "28.00")
    got = client_for(club["coach"]).get(f"/api/archers/{club['archer1'].pk}/").data
    assert got["details"]["bow_types"] == ["recurve"]


def test_an_archer_sees_their_own_but_not_their_coaches_details(client_for, club):
    give_details(club["archer1"])
    give_details(club["coach"])
    rows = members(client_for(club["archer1"]), club["a"])
    assert rows[club["archer1"].pk]["details"]["gender"] == "male"
    assert rows[club["coach"].pk]["details"] is None  # archers see the staff in this list


def test_fellow_archers_and_other_teams_see_nothing(client_for, club):
    give_details(club["archer1"])
    assert club["archer1"].pk not in members(client_for(club["archer2"]), club["a"])
    assert client_for(club["archer2"]).get(f"/api/archers/{club['archer1'].pk}/").status_code == 404
    assert client_for(club["b_admin"]).get(f"/api/archers/{club['archer1'].pk}/").status_code == 404


def test_the_visibility_of_the_profile_does_not_hide_them_from_coaches(client_for, club):
    give_details(club["archer1"])
    club["archer1"].profile.visibility = "me"
    club["archer1"].profile.save()
    assert members(client_for(club["coach"]), club["a"])[club["archer1"].pk]["details"]["gender"] == "male"


# --- the coach, for a profile without an account ------------------------------------------------


def test_a_coach_writes_the_details_of_a_profile_without_an_account(client_for, club, managed):
    coach = client_for(club["coach"])
    res = coach.patch(f"/api/teams/{club['a'].pk}/archers/{managed.pk}/", DETAILS, format="json")
    assert res.status_code == 200, res.data
    assert res.data["details"]["affiliations"][0] == {"association": "dsb-ns", "club": None, "licence_number": "12-345"}
    managed.profile.refresh_from_db()
    assert (managed.profile.bow_types, managed.profile.gender, managed.profile.draw_length) == (["recurve", "longbow"], "female", Decimal("27.5"))
    res = coach.patch(f"/api/teams/{club['a'].pk}/archers/{managed.pk}/", {"bow_types": ["recurve", "recurve"]}, format="json")
    assert res.status_code == 400


def test_a_coach_cannot_change_the_details_of_an_archer_with_an_account(client_for, club):
    res = client_for(club["coach"]).patch(f"/api/teams/{club['a'].pk}/archers/{club['archer1'].pk}/", DETAILS, format="json")
    assert res.status_code == 404
    assert not Affiliation.objects.exists()


# --- taking over, moving, export ----------------------------------------------------------------


def test_taking_over_a_profile_fills_the_empty_fields_and_keeps_the_own(client_for, club, managed, make_user):
    client_for(club["coach"]).patch(
        f"/api/teams/{club['a'].pk}/archers/{managed.pk}/",
        {**DETAILS, "dominant_hand": "left", "date_of_birth": "2012-03-04"},
        format="json",
    )
    me = make_user("max@x.test", "Max")
    me.profile.gender = "male"
    me.profile.save()
    Affiliation.objects.create(user=me, association="dfbv", licence_number="mine")
    code = claim_code(client_for, club, managed)
    assert client_for(me).post("/api/claims/redeem/", {"invite_code": code}, format="json").status_code == 201
    me.profile.refresh_from_db()
    assert me.profile.gender == "male"  # their own
    assert (me.profile.dominant_hand, str(me.profile.date_of_birth), me.profile.bow_types) == ("left", "2012-03-04", ["recurve", "longbow"])
    assert me.profile.draw_length == Decimal("27.5")
    rows = [(a.association, a.licence_number) for a in me.affiliations.all()]
    assert rows == [("dfbv", "mine"), ("dsb-ns", "12-345")]  # theirs first, the same association not twice


def test_moving_an_account_takes_the_details_along(club, make_user):
    old = club["archer1"]
    give_details(old)
    new = User.objects.create_user("new@gmail.test")
    Affiliation.objects.create(user=new, association="wa")
    report = transfer.transfer_account(old, new)
    new.profile.refresh_from_db()
    assert (new.profile.gender, new.profile.bow_types, new.profile.draw_length) == ("male", ["recurve"], Decimal("28.0"))
    assert [a.association for a in new.affiliations.all()] == ["dsb-by"] and report.moved["core.Affiliation.user"] == 1
    old.profile.refresh_from_db()
    assert (old.profile.gender, old.profile.bow_types, old.profile.draw_length) == ("", [], None)


def test_the_export_has_the_details(client_for, club):
    give_details(club["archer1"])
    d = doc(client_for, club["archer1"])["profile"]
    assert d["affiliations"] == [{"association": "dsb-by", "club": None, "licence_number": "B1"}]
    assert (d["bow_types"], d["gender"], d["draw_length"]) == (["recurve"], "male", 28.0)


def test_the_details_go_with_the_account(club):
    give_details(club["archer1"])
    club["archer1"].delete()
    assert not Affiliation.objects.exists()


def test_the_draw_weight_is_on_the_fingers():
    from equipment.models import Bow

    assert Bow._meta.get_field("draw_weight").help_text == "Draw weight on the fingers in lb"
    assert Role.ARCHER  # imported for the fixtures' sake
