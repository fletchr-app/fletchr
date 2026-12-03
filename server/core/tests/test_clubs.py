"""Clubs (#229): a list on the server, the club in a membership row of #228. A new club is unconfirmed: only its maker
and their teammates find it until it is confirmed (or merged) in the admin. The club follows the profile visibility;
association and licence number stay with the person and their coaches."""

import pytest
from django.contrib.admin.sites import AdminSite
from django.db import IntegrityError, transaction

from core import clubs, transfer
from core.admin import ClubAdmin
from core.models import Affiliation, Club, User
from core.tests.test_managed_archers import claim_code, managed  # noqa: F401 (fixture)
from privacy.tests.test_export import doc

ME = "/api/me/"
CLUBS = "/api/clubs/"


def make_club(name="BSV Göttingen", town="Göttingen", confirmed=True, by=None, country="DE", associations=()):
    return Club.objects.create(name=name, town=town, country=country, confirmed=confirmed, created_by=by, associations=list(associations))


def names(res):
    return [c["name"] for c in res.data]


def rows(client, *rows):
    return client.patch(ME, {"profile": {"affiliations": list(rows)}}, format="json")


# --- search and creating -------------------------------------------------------------------------


def test_search_finds_confirmed_clubs_by_name_or_town_without_minding_case_or_accents(client_for, club):
    make_club()
    make_club("SV Weende", town="Göttingen")
    make_club("Bogensport Hamburg", town="Hamburg")
    me = client_for(club["b_archer"])
    assert names(me.get(CLUBS, {"q": "gött"})) == ["BSV Göttingen", "SV Weende"]  # the name first, then the town
    assert names(me.get(CLUBS, {"q": "GOTTINGEN"})) == ["BSV Göttingen", "SV Weende"]
    assert names(me.get(CLUBS, {"q": "goett"})) == ["BSV Göttingen", "SV Weende"]  # the umlaut written out
    assert names(me.get(CLUBS, {"q": "hamb"})) == ["Bogensport Hamburg"]
    assert me.get(CLUBS, {"q": "g"}).data == []  # two characters at least
    assert names(me.get(CLUBS, {"q": "Bogensprt"})) == ["Bogensport Hamburg"]  # a typo


def test_an_unconfirmed_club_is_found_by_its_maker_and_their_teammates_only(client_for, club):
    make_club("SV Neustadt", town="Neustadt", confirmed=False, by=club["archer1"])
    for who in ("archer1", "archer2", "coach", "admin"):
        res = client_for(club[who]).get(CLUBS, {"q": "neust"})
        assert names(res) == ["SV Neustadt"], who
    assert client_for(club["archer1"]).get(CLUBS, {"q": "neust"}).data[0]["mine"] is True
    assert client_for(club["archer2"]).get(CLUBS, {"q": "neust"}).data[0]["mine"] is False
    assert client_for(club["b_archer"]).get(CLUBS, {"q": "neust"}).data == []


def test_anyone_signed_in_makes_a_club_and_it_starts_unconfirmed(client_for, club):
    res = client_for(club["b_archer"]).post(CLUBS, {"name": "  SV   Altstadt ", "country": "de", "town": "Neustadt", "associations": ["dsb-ns"]}, format="json")
    assert res.status_code == 201, res.data
    made = Club.objects.get(pk=res.data["club"]["id"])
    assert (made.name, made.country, made.town, made.associations, made.confirmed, made.created_by) == ("SV Altstadt", "DE", "Neustadt", ["dsb-ns"], False, club["b_archer"])
    assert res.data["club"]["mine"] is True
    assert client_for().post(CLUBS, {"name": "X", "country": "DE", "town": "Y"}, format="json").status_code == 401


def test_a_small_server_confirms_new_clubs_at_once(client_for, club, settings):
    settings.CLUBS_CONFIRMED_AT_ONCE = True
    res = client_for(club["archer1"]).post(CLUBS, {"name": "SV Altstadt", "country": "DE", "town": "Neustadt"}, format="json")
    assert res.data["club"]["confirmed"] is True


@pytest.mark.parametrize(
    "body",
    [
        {"name": "", "country": "DE", "town": "Neustadt"},
        {"name": "SV", "country": "DE", "town": " "},
        {"name": "SV", "country": "XY", "town": "Neustadt"},
        {"name": "SV", "country": "DE", "town": "Neustadt", "associations": ["nope"]},
        {"name": "SV", "town": "Neustadt"},
    ],
)
def test_a_club_needs_a_name_a_country_and_a_town(client_for, club, body):
    assert client_for(club["archer1"]).post(CLUBS, body, format="json").status_code == 400


def test_similar_names_come_back_before_a_club_is_made(client_for, club):
    make_club("BSV Göttingen e.V.")
    me = client_for(club["archer1"])
    res = me.post(CLUBS, {"name": "BSV Gottingen", "country": "DE", "town": "Weende"}, format="json")
    assert res.status_code == 200 and res.data["club"] is None and [c["name"] for c in res.data["similar"]] == ["BSV Göttingen e.V."]
    assert me.post(CLUBS, {"name": "BSV Gottingen", "country": "AT", "town": "Wien"}, format="json").status_code == 201  # another country
    res = me.post(CLUBS, {"name": "BSV Gottingen", "country": "DE", "town": "Weende", "force": True}, format="json")
    assert res.status_code == 201


def test_the_same_club_is_never_made_twice(client_for, club):
    make_club("BSV Göttingen e.V.")
    res = client_for(club["archer1"]).post(CLUBS, {"name": "bsv göttingen", "country": "DE", "town": "göttingen", "force": True}, format="json")
    assert res.status_code == 200 and res.data["club"] is None and len(res.data["similar"]) == 1 and res.data["exists"] is True
    res = client_for(club["archer1"]).post(CLUBS, {"name": "BSV Goettingen", "country": "DE", "town": "Göttingen", "force": True}, format="json")
    assert res.data["club"] is None
    assert Club.objects.count() == 1


def test_making_clubs_is_throttled(client_for, club, settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {**settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "club_create": "2/day"}}
    from rest_framework.settings import api_settings
    from rest_framework.throttling import ScopedRateThrottle

    ScopedRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES
    try:
        me = client_for(club["archer1"])
        codes = [me.post(CLUBS, {"name": f"Club {n}", "country": "DE", "town": f"Town {n}", "force": True}, format="json").status_code for n in "ABC"]
        assert codes == [201, 201, 429]
        assert me.get(CLUBS, {"q": "club"}).status_code == 200  # the search is not
    finally:
        settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK}
        ScopedRateThrottle.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES


# --- the club in a row ---------------------------------------------------------------------------


def test_the_archer_puts_a_club_in_a_row(client_for, club):
    bsv = make_club(associations=["dsb-ns"])
    me = client_for(club["archer1"])
    res = rows(me, {"association": "dsb-ns", "club_id": bsv.pk, "licence_number": "1"}, {"club_id": bsv.pk})
    assert res.status_code == 200, res.data
    got = me.get(ME).data["profile"]["affiliations"]
    assert [(r["association"], r["club"]["name"], r["licence_number"]) for r in got] == [("dsb-ns", "BSV Göttingen", "1"), ("", "BSV Göttingen", "")]
    assert got[0]["club"]["mine"] is False and got[0]["club"]["confirmed"] is True


def test_a_row_needs_an_association_or_a_club(client_for, club):
    assert rows(client_for(club["archer1"]), {"licence_number": "1"}).status_code == 400


def test_the_same_association_and_club_twice_is_refused(client_for, club):
    bsv, weende = make_club(), make_club("SV Weende")
    me = client_for(club["archer1"])
    assert rows(me, {"association": "dsb-ns", "club_id": bsv.pk}, {"association": "dsb-ns", "club_id": bsv.pk}).status_code == 400
    assert rows(me, {"association": "dsb-ns"}, {"association": "dsb-ns"}).status_code == 400
    assert rows(me, {"association": "dsb-ns", "club_id": bsv.pk}, {"association": "dsb-ns", "club_id": weende.pk}).status_code == 200  # two clubs of one association


def test_the_database_refuses_the_same_association_and_club_twice(club):
    bsv = make_club()
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", club=bsv)
    with pytest.raises(IntegrityError), transaction.atomic():
        Affiliation.objects.create(user=club["archer1"], association="dsb-ns", club=bsv, position=1)
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", position=1)  # without a club the serializer checks
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", position=2)


def test_an_unconfirmed_club_of_another_circle_cannot_be_chosen(client_for, club):
    theirs = make_club("SV Neustadt", confirmed=False, by=club["b_admin"])
    assert rows(client_for(club["archer1"]), {"club_id": theirs.pk}).status_code == 400
    assert rows(client_for(club["archer1"]), {"club_id": 99999}).status_code == 400
    assert rows(client_for(club["b_archer"]), {"club_id": theirs.pk}).status_code == 200  # a teammate of the maker


def test_a_club_a_row_has_already_stays_when_the_rows_are_saved_again(client_for, club):
    """The coach chose it for the profile, the archer took the profile over: saving keeps it, although they would not find it."""
    theirs = make_club("SV Neustadt", confirmed=False, by=club["b_admin"])
    Affiliation.objects.create(user=club["archer1"], club=theirs)
    assert rows(client_for(club["archer1"]), {"club_id": theirs.pk, "licence_number": "7"}).status_code == 200


def test_a_coach_chooses_a_club_for_a_profile_without_an_account(client_for, club, managed):
    made = make_club("SV Neustadt", confirmed=False, by=club["admin"])
    coach = client_for(club["coach"])
    res = coach.patch(f"/api/teams/{club['a'].pk}/archers/{managed.pk}/", {"affiliations": [{"association": "dsb-ns", "club_id": made.pk}]}, format="json")
    assert res.status_code == 200, res.data
    assert res.data["details"]["affiliations"][0]["club"]["name"] == "SV Neustadt"
    other = make_club("SV Altstadt", confirmed=False, by=club["b_admin"])
    res = coach.patch(f"/api/teams/{club['a'].pk}/archers/{managed.pk}/", {"affiliations": [{"club_id": other.pk}]}, format="json")
    assert res.status_code == 400


# --- who sees the club ---------------------------------------------------------------------------


def test_the_club_follows_the_profile_visibility_and_the_licence_stays_private(client_for, club):
    bsv = make_club()
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", club=bsv, licence_number="secret")
    page = client_for(club["archer2"]).get(f"/api/people/{club['archer1'].pk}/")
    assert page.status_code == 200
    assert [c["name"] for c in page.data["clubs"]] == ["BSV Göttingen"]
    assert "secret" not in str(page.data) and "dsb-ns" not in str(page.data["clubs"])
    assert client_for(club["b_archer"]).get(f"/api/people/{club['archer1'].pk}/").status_code == 404
    club["archer1"].profile.visibility = "coaches"
    club["archer1"].profile.save()
    assert client_for(club["archer2"]).get(f"/api/people/{club['archer1'].pk}/").status_code == 404
    coach_page = client_for(club["coach"]).get(f"/api/people/{club['archer1'].pk}/")
    assert [c["name"] for c in coach_page.data["clubs"]] == ["BSV Göttingen"]


def test_the_page_lists_each_club_once(client_for, club):
    bsv = make_club()
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", club=bsv)
    Affiliation.objects.create(user=club["archer1"], association="dfbv", club=bsv, position=1)
    assert len(client_for(club["archer2"]).get(f"/api/people/{club['archer1'].pk}/").data["clubs"]) == 1


# --- the admin -----------------------------------------------------------------------------------


class _Request:
    def __init__(self, user):
        self.user = user
        self._messages = []


@pytest.fixture
def club_admin(monkeypatch):
    admin = ClubAdmin(Club, AdminSite())
    monkeypatch.setattr(admin, "message_user", lambda request, text, level=None: request._messages.append(text))
    return admin


def test_merging_moves_the_rows_and_drops_doubles(club, club_admin):
    right = make_club("BSV Göttingen")
    wrong = make_club("BSV Gotingen", confirmed=False, by=club["archer1"])
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", club=wrong, licence_number="1")
    Affiliation.objects.create(user=club["archer2"], association="dsb-ns", club=wrong)
    Affiliation.objects.create(user=club["archer2"], association="dsb-ns", club=right, position=1)
    club_admin.merge(_Request(club["admin"]), Club.objects.filter(pk__in=[right.pk, wrong.pk]))
    assert not Club.objects.filter(pk=wrong.pk).exists()
    assert list(club["archer1"].affiliations.values_list("club", "licence_number")) == [(right.pk, "1")]
    assert list(club["archer2"].affiliations.values_list("club", flat=True)) == [right.pk]


def test_merging_needs_exactly_one_confirmed_club(club, club_admin):
    a, b = make_club("A"), make_club("B")
    request = _Request(club["admin"])
    club_admin.merge(request, Club.objects.filter(pk__in=[a.pk, b.pk]))
    assert Club.objects.count() == 2 and "exactly one confirmed" in request._messages[0]


def test_deleting_an_unconfirmed_club_keeps_the_rows(club, club_admin):
    bad = make_club("Rubbish", confirmed=False, by=club["archer1"])
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", club=bad, licence_number="1")
    club_admin.delete_queryset(_Request(club["admin"]), Club.objects.filter(pk=bad.pk))
    assert list(club["archer1"].affiliations.values_list("association", "club", "licence_number")) == [("dsb-ns", None, "1")]


def test_a_confirmed_club_in_use_is_not_deleted(club, club_admin):
    used, unused = make_club("Used"), make_club("Unused")
    Affiliation.objects.create(user=club["archer1"], club=used)
    request = _Request(club["admin"])
    assert club_admin.has_delete_permission(request, used) is False
    club_admin.delete_queryset(request, Club.objects.filter(pk__in=[used.pk, unused.pk]))
    assert list(Club.objects.values_list("name", flat=True)) == ["Used"]


# --- taking over, moving, export ------------------------------------------------------------------


def test_taking_over_a_profile_adds_rows_with_another_club(client_for, club, managed, make_user):
    bsv, weende = make_club(), make_club("SV Weende")
    Affiliation.objects.create(user=managed, association="dsb-ns", club=bsv, licence_number="theirs")
    Affiliation.objects.create(user=managed, association="dsb-ns", club=weende, position=1)
    me = make_user("max@x.test", "Max")
    Affiliation.objects.create(user=me, association="dsb-ns", club=bsv, licence_number="mine")
    code = claim_code(client_for, club, managed)
    assert client_for(me).post("/api/claims/redeem/", {"invite_code": code}, format="json").status_code == 201
    assert [(a.club.name, a.licence_number) for a in me.affiliations.all()] == [("BSV Göttingen", "mine"), ("SV Weende", "")]


def test_moving_an_account_takes_the_clubs_it_made(club):
    old = club["archer1"]
    made = make_club("SV Neustadt", confirmed=False, by=old)
    new = User.objects.create_user("new@gmail.test")
    transfer.transfer_account(old, new)
    made.refresh_from_db()
    assert made.created_by == new


def test_a_deleted_account_leaves_its_clubs_without_a_maker(club):
    made = make_club("SV Neustadt", confirmed=False, by=club["archer1"])
    club["archer1"].delete()
    made.refresh_from_db()
    assert made.created_by is None and not clubs.visible_to(club["archer2"]).filter(pk=made.pk).exists()


def test_the_export_has_the_club_of_each_row_and_the_clubs_made(client_for, club):
    bsv = make_club()
    make_club("SV Neustadt", town="Neustadt", confirmed=False, by=club["archer1"])
    Affiliation.objects.create(user=club["archer1"], association="dsb-ns", club=bsv)
    d = doc(client_for, club["archer1"])["profile"]
    assert d["affiliations"][0]["club"] == {"name": "BSV Göttingen", "town": "Göttingen", "country": "DE"}
    assert d["clubs_created"] == [{"name": "SV Neustadt", "town": "Neustadt", "country": "DE", "confirmed": False}]


def test_the_country_list_is_the_iso_list():
    assert len(clubs.countries()) == 249 and {"DE", "AT", "CH", "NL"} <= clubs.countries() and "EU" not in clubs.countries()
