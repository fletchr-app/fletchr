"""The default for training and equipment (#232): `friends` for a new account, `coaches` for an archer under 18 who did
not choose a level, and for a profile without an account. specs/design/session-visibility.md"""

import importlib
from datetime import date

from django.apps import apps
from django.utils import timezone

from core.models import Profile, User
from training.tests.test_training import SESSION, new_id

FIELDS = ("training_visibility", "equipment_visibility")


def birth(years):
    today = timezone.localdate()
    return date(today.year - years, 1, 1).isoformat()


def levels(user):
    user.profile.refresh_from_db()
    return tuple(getattr(user.profile, f) for f in FIELDS)


def test_a_new_account_shares_with_friends(make_user, client_for):
    me = make_user("new@a.test")
    assert levels(me) == ("friends", "friends")
    assert client_for(me).put(f"/api/sessions/{new_id()}/", SESSION, format="json").data["visibility"] == "friends"


def test_a_profile_without_an_account_stays_with_its_coaches(db):
    assert levels(User.objects.create_managed("Kid")) == ("coaches", "coaches")


def test_a_date_of_birth_under_18_lowers_both(make_user, client_for):
    me = make_user("kid@a.test")
    assert client_for(me).patch("/api/me/", {"profile": {"date_of_birth": birth(14)}}, format="json").status_code == 200
    assert levels(me) == ("coaches", "coaches")


def test_an_adult_or_unknown_age_keeps_friends(make_user, client_for):
    me = make_user("adult@a.test")
    assert client_for(me).patch("/api/me/", {"profile": {"date_of_birth": birth(30)}}, format="json").status_code == 200
    assert levels(me) == ("friends", "friends")


def test_a_level_the_archer_chose_is_kept(make_user, client_for):
    me = make_user("kid@a.test")
    c = client_for(me)
    assert c.patch("/api/me/", {"profile": {"training_visibility": "friends"}}, format="json").status_code == 200
    assert c.patch("/api/me/", {"profile": {"date_of_birth": birth(14)}}, format="json").status_code == 200
    assert levels(me) == ("friends", "coaches")


def test_a_minor_may_still_choose_friends(make_user, client_for):
    me = make_user("kid@a.test")
    c = client_for(me)
    assert c.patch("/api/me/", {"profile": {"date_of_birth": birth(14)}}, format="json").status_code == 200
    assert c.patch("/api/me/", {"profile": {"equipment_visibility": "friends"}}, format="json").status_code == 200
    assert levels(me) == ("coaches", "friends")


def test_the_same_request_with_a_level_and_a_minor_date_keeps_the_level(make_user, client_for):
    me = make_user("kid@a.test")
    body = {"profile": {"date_of_birth": birth(14), "training_visibility": "friends"}}
    assert client_for(me).patch("/api/me/", body, format="json").status_code == 200
    assert levels(me) == ("friends", "coaches")


def test_an_adult_date_later_does_not_raise_it_again(make_user, client_for):
    me = make_user("kid@a.test")
    c = client_for(me)
    c.patch("/api/me/", {"profile": {"date_of_birth": birth(14)}}, format="json")
    c.patch("/api/me/", {"profile": {"date_of_birth": birth(30)}}, format="json")
    assert levels(me) == ("coaches", "coaches")


def test_a_save_of_some_fields_writes_the_lowering_too(make_user):
    """A claim takes the date of birth over with `update_fields`; the lowered levels must be written with it."""
    me = make_user("kid@a.test")
    me.profile.date_of_birth = date(timezone.localdate().year - 12, 1, 1)
    me.profile.save(update_fields=["date_of_birth"])
    assert levels(me) == ("coaches", "coaches")


def test_the_migration_marks_levels_other_than_the_old_default_as_chosen(make_user):
    picked, kept = make_user("picked@a.test"), make_user("kept@a.test")
    Profile.objects.filter(user=picked).update(training_visibility="team", equipment_visibility="coaches")
    Profile.objects.filter(user=kept).update(training_visibility="coaches", equipment_visibility="coaches")
    Profile.objects.update(training_visibility_chosen=False, equipment_visibility_chosen=False)
    importlib.import_module("core.migrations.0029_default_visibility_friends").mark_chosen(apps, None)
    flags = lambda u: tuple(Profile.objects.filter(user=u).values_list("training_visibility_chosen", "equipment_visibility_chosen").get())  # noqa: E731
    assert flags(picked) == (True, False) and flags(kept) == (False, False)
