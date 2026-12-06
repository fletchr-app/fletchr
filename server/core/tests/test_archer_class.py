"""The archer's class (#230): calculated from date of birth, gender, bow types and association, a coach's class for one
season. specs/plans/2026-12-06-archer-class.md"""

from datetime import date, timedelta

import pytest
from django.utils import timezone

from core import archer_class, transfer
from core.models import Affiliation, ClassOverride, User
from core.tests.test_archer_details import members
from core.tests.test_managed_archers import claim_code, create, managed, results  # noqa: F401 (fixture)
from privacy.tests.test_export import doc

DSB, WA = archer_class.load()["dsb"], archer_class.load()["wa"]


def archer(user, born=None, gender="male", bows=("recurve",), association="dsb-ns"):
    p = user.profile
    p.date_of_birth, p.gender, p.bow_types = born, gender, list(bows)
    p.save()
    if association:
        Affiliation.objects.create(user=user, association=association)
    return user


def born_for(table, age, day=None):
    """A date of birth that gives `age` in the season of `day` (today)."""
    return date(archer_class.season_of(table, day or timezone.localdate()) - age, 6, 15)


def url(club, user):
    return f"/api/teams/{club['a'].pk}/members/{user.pk}/class/"


# --- the tables ---------------------------------------------------------------------------------


@pytest.mark.parametrize("table", [DSB, WA])
def test_each_age_from_11_has_exactly_one_class(table):
    for age in range(11, 100):
        assert sum((c["min"] is None or age >= c["min"]) and (c["max"] is None or age <= c["max"]) for c in table["classes"]) == 1, age


@pytest.mark.parametrize(
    "age, key",
    [(10, None), (11, "schueler-b"), (12, "schueler-b"), (13, "schueler-a"), (14, "schueler-a"), (15, "jugend"), (17, "jugend"),
     (18, "junioren"), (20, "junioren"), (21, "herren-damen"), (49, "herren-damen"), (50, "master"), (65, "master"), (66, "senioren"), (90, "senioren")],
)
def test_the_dsb_classes_at_their_limits(age, key):
    found = archer_class.class_for_age(DSB, age)
    assert (found and found["key"]) == key


@pytest.mark.parametrize("age, key", [(8, "u15"), (14, "u15"), (15, "u18"), (17, "u18"), (18, "u21"), (20, "u21"), (21, "open"), (49, "open"), (50, "50plus")])
def test_the_wa_classes_at_their_limits(age, key):
    assert archer_class.class_for_age(WA, age)["key"] == key


def test_the_dsb_sport_year_starts_on_october_1_and_wa_on_january_1():
    assert archer_class.season_of(DSB, date(2026, 9, 30)) == 2026
    assert archer_class.season_of(DSB, date(2026, 10, 1)) == 2027
    assert archer_class.season_of(DSB, date(2027, 1, 1)) == 2027
    assert archer_class.season_of(WA, date(2026, 12, 31)) == 2026
    assert archer_class.season_of(WA, date(2027, 1, 1)) == 2027


def test_the_dsb_table_is_valid_for_another_half_year():
    """Fails half a year before the DSB table runs out: time to put the next one into shared/archer-classes.json."""
    assert archer_class.is_valid_for(DSB, archer_class.season_of(DSB, timezone.localdate() + timedelta(days=183)))


# --- the class of an archer ---------------------------------------------------------------------


def test_a_dsb_archer_gets_the_dsb_class_with_a_number_per_bow_type(make_user):
    me = archer(make_user("a@x.test"), born_for(DSB, 16), "female", ("recurve", "barebow", "compound", "longbow"))
    got = archer_class.current(me)
    assert (got["table"], got["key"], got["name"], got["overridden"]) == ("dsb", "jugend", "Jugend w", False)
    assert got["bows"] == [
        {"bow_type": "recurve", "number": 31}, {"bow_type": "barebow", "number": 231},
        {"bow_type": "compound", "number": 131}, {"bow_type": "longbow", "number": None},
    ]


def test_the_age_changes_with_the_dsb_sport_year_on_october_1(make_user):
    me = archer(make_user("a@x.test"), date(2009, 3, 1))
    assert archer_class.current(me, date(2026, 9, 30))["key"] == "jugend"  # sport year 2026: 17
    got = archer_class.current(me, date(2026, 10, 1))
    assert (got["season"], got["key"]) == (2027, "junioren")  # sport year 2027: 18, before the birthday


def test_everybody_without_a_dsb_association_gets_the_wa_class(make_user):
    for i, association in enumerate(["dfbv", "wa", "other", None]):
        me = archer(make_user(f"{i}@x.test"), born_for(WA, 16), association=association)
        got = archer_class.current(me)
        assert (got["table"], got["name"], got["bows"]) == ("wa", "U18 Men", [{"bow_type": "recurve", "number": None}])


def test_dsb_wins_over_other_associations(make_user):
    me = archer(make_user("a@x.test"), born_for(DSB, 30), association="wa")
    Affiliation.objects.create(user=me, association="dsb-by", position=1)
    assert archer_class.current(me)["table"] == "dsb"


def test_without_a_gender_the_class_has_no_number(make_user):
    got = archer_class.current(archer(make_user("a@x.test"), born_for(DSB, 30), gender=""))
    assert (got["name"], got["bows"]) == ("Herren/Damen", [{"bow_type": "recurve", "number": None}])


def test_no_class_without_a_date_of_birth_or_under_11(make_user):
    assert archer_class.current(archer(make_user("a@x.test"))) is None
    assert archer_class.current(archer(make_user("b@x.test"), born_for(DSB, 10))) is None


def test_no_class_in_a_season_the_table_does_not_know(make_user):
    me = archer(make_user("a@x.test"), date(2000, 1, 1))
    assert archer_class.current(me, date(2028, 10, 1)) is None  # sport year 2029


# --- who sees it --------------------------------------------------------------------------------


def test_the_archer_and_the_coaches_see_the_class_fellow_archers_do_not(client_for, club):
    archer(club["archer1"], born_for(DSB, 16))
    assert client_for(club["archer1"]).get("/api/me/").data["profile"]["archer_class"]["key"] == "jugend"
    assert members(client_for(club["coach"]), club["a"])[club["archer1"].pk]["details"]["archer_class"]["key"] == "jugend"
    assert client_for(club["coach"]).get(f"/api/archers/{club['archer1'].pk}/").data["details"]["archer_class"]["name"] == "Jugend m"
    assert members(client_for(club["archer2"]), club["a"]).get(club["archer1"].pk, {}).get("details") is None


def test_without_a_class_it_is_null(client_for, club):
    assert client_for(club["archer1"]).get("/api/me/").data["profile"]["archer_class"] is None


# --- the coach's class for a season -------------------------------------------------------------


def test_a_coach_sets_a_class_for_this_season(client_for, club):
    archer(club["archer1"], born_for(DSB, 16))
    c = client_for(club["coach"])
    got = c.get(url(club, club["archer1"])).data
    assert [k["key"] for k in got["classes"]][:3] == ["schueler-b", "schueler-a", "jugend"]
    res = c.put(url(club, club["archer1"]), {"class_key": "junioren"}, format="json")
    assert res.status_code == 200
    now = res.data["archer_class"]
    assert (now["key"], now["name"], now["suggested_key"], now["overridden"], now["set_by"]) == ("junioren", "Junioren m", "jugend", True, "coach")
    assert now["bows"] == [{"bow_type": "recurve", "number": 40}]
    assert client_for(club["archer1"]).get("/api/me/").data["profile"]["archer_class"]["key"] == "junioren"


def test_the_class_of_a_coach_works_without_a_date_of_birth(client_for, club):
    archer(club["archer1"])
    res = client_for(club["coach"]).put(url(club, club["archer1"]), {"class_key": "herren-damen"}, format="json")
    assert (res.data["archer_class"]["key"], res.data["archer_class"]["suggested_key"]) == ("herren-damen", None)


def test_the_class_ends_with_the_season(club):
    me = archer(club["archer1"], date(2010, 3, 1))
    ClassOverride.objects.create(user=me, table="dsb", season=2027, class_key="herren-damen", set_by=club["coach"])
    assert archer_class.current(me, date(2027, 9, 30))["key"] == "herren-damen"
    assert archer_class.current(me, date(2027, 10, 1))["key"] == "junioren"  # sport year 2028: 18


def test_back_to_the_calculated_class(client_for, club):
    archer(club["archer1"], born_for(DSB, 16))
    c = client_for(club["coach"])
    c.put(url(club, club["archer1"]), {"class_key": "junioren"}, format="json")
    res = c.delete(url(club, club["archer1"]))
    assert (res.data["archer_class"]["key"], res.data["archer_class"]["overridden"]) == ("jugend", False)
    assert not ClassOverride.objects.exists()


def test_the_last_coach_wins(client_for, club, join):
    archer(club["archer1"], born_for(DSB, 16))
    client_for(club["coach"]).put(url(club, club["archer1"]), {"class_key": "junioren"}, format="json")
    res = client_for(club["admin"]).put(url(club, club["archer1"]), {"class_key": "herren-damen"}, format="json")
    assert (res.data["archer_class"]["key"], res.data["archer_class"]["set_by"]) == ("herren-damen", "admin")
    assert ClassOverride.objects.count() == 1


def test_only_coaches_of_the_team_set_a_class(client_for, club):
    archer(club["archer1"], born_for(DSB, 16))
    assert client_for(club["archer2"]).put(url(club, club["archer1"]), {"class_key": "junioren"}, format="json").status_code == 403
    assert client_for(club["archer1"]).put(url(club, club["archer1"]), {"class_key": "junioren"}, format="json").status_code == 403
    assert client_for(club["b_admin"]).put(url(club, club["archer1"]), {"class_key": "junioren"}, format="json").status_code == 404
    other = f"/api/teams/{club['a'].pk}/members/{club['b_archer'].pk}/class/"
    assert client_for(club["coach"]).put(other, {"class_key": "junioren"}, format="json").status_code == 404
    assert not ClassOverride.objects.exists()


def test_a_class_of_another_table_is_refused(client_for, club):
    archer(club["archer1"], born_for(DSB, 16))
    assert client_for(club["coach"]).put(url(club, club["archer1"]), {"class_key": "u18"}, format="json").status_code == 400


def test_a_coach_sets_the_class_of_a_profile_without_an_account(client_for, club, managed):
    res = client_for(club["coach"]).put(url(club, managed), {"class_key": "u18"}, format="json")  # no association: WA
    assert res.status_code == 200 and res.data["archer_class"]["name"] == "U18"


# --- with the account ---------------------------------------------------------------------------


def test_moving_an_account_takes_the_classes_along_the_sources_win(club):
    old, new = club["archer1"], User.objects.create_user("new@gmail.test")
    ClassOverride.objects.create(user=old, table="dsb", season=2027, class_key="junioren")
    ClassOverride.objects.create(user=new, table="dsb", season=2027, class_key="master")
    ClassOverride.objects.create(user=new, table="wa", season=2027, class_key="open")
    report = transfer.transfer_account(old, new)
    assert sorted(new.class_overrides.values_list("table", "class_key")) == [("dsb", "junioren"), ("wa", "open")]
    assert report.moved["core.ClassOverride.user"] == 1


def test_taking_over_a_profile_takes_the_class_unless_the_account_has_one(client_for, club, managed, make_user):
    ClassOverride.objects.create(user=managed, table="dsb", season=2027, class_key="junioren")
    ClassOverride.objects.create(user=managed, table="wa", season=2027, class_key="u21")
    me = make_user("max@x.test", "Max")
    ClassOverride.objects.create(user=me, table="wa", season=2027, class_key="open")
    code = claim_code(client_for, club, managed)
    assert client_for(me).post("/api/claims/redeem/", {"invite_code": code}, format="json").status_code == 201
    assert sorted(me.class_overrides.values_list("table", "class_key")) == [("dsb", "junioren"), ("wa", "open")]


def test_the_export_has_the_classes_and_they_go_with_the_account(client_for, club):
    ClassOverride.objects.create(user=club["archer1"], table="dsb", season=2027, class_key="junioren", set_by=club["coach"])
    got = doc(client_for, club["archer1"])["profile"]["class_overrides"]
    assert [(o["table"], o["season"], o["class"]) for o in got] == [("dsb", 2027, "junioren")]
    club["coach"].delete()
    assert ClassOverride.objects.get().set_by is None
    club["archer1"].delete()
    assert not ClassOverride.objects.exists()
