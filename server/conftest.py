import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from core.models import Invite, Role, Team, TeamMember, User


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    cache.clear()


@pytest.fixture(autouse=True)
def fast_password_hashing(settings):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def media_in_a_temporary_folder(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture(autouse=True)
def mail_without_threads(monkeypatch):
    monkeypatch.setattr("core.mail.run_in_background", lambda function, *args: function(*args))


@pytest.fixture
def make_user(db):
    def make(email, name=""):
        user = User.objects.create_user(email, "correct-horse-battery")
        user.profile.name = name or email.split("@")[0]
        user.profile.save()
        return user

    return make


@pytest.fixture
def join(db):
    def _join(user, team, role):
        return TeamMember.objects.create(team=team, user=user, role=role)

    return _join


@pytest.fixture
def client_for():
    def make(user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    return make


@pytest.fixture
def club(make_user, join):
    """Team A: one admin, one coach, two archers. Team B: its own admin and archer. They all share training and
    equipment with their coaches only (the default before #232), so the access tests start from the narrowest shared
    level; tests of the default itself make their own user."""
    a = Team.objects.create(name="Team A")
    b = Team.objects.create(name="Team B")
    people = {
        "admin": make_user("admin@a.test"),
        "coach": make_user("coach@a.test"),
        "archer1": make_user("archer1@a.test"),
        "archer2": make_user("archer2@a.test"),
        "b_admin": make_user("admin@b.test"),
        "b_archer": make_user("archer@b.test"),
    }
    for user in people.values():
        user.profile.training_visibility = user.profile.equipment_visibility = "coaches"
        user.profile.save()
    join(people["admin"], a, Role.ADMIN)
    join(people["coach"], a, Role.COACH)
    join(people["archer1"], a, Role.ARCHER)
    join(people["archer2"], a, Role.ARCHER)
    join(people["b_admin"], b, Role.ADMIN)
    join(people["b_archer"], b, Role.ARCHER)
    return {"a": a, "b": b, **people}


@pytest.fixture
def technique_form(club):
    """Teams A and B with the shooting technique form, made in English from the form that ships with Fletchr, as a coach
    would by picking it. (Until #202 every team got it on its own.)"""
    from django.utils import translation

    from evaluations.defaults import starters
    from evaluations.models import Template, TemplateVersion

    with translation.override("en"):
        form = starters()[0]
    for team in (club["a"], club["b"]):
        template = Template.objects.create(team=team, name=form["name"])
        TemplateVersion.objects.create(template=template, number=1, name=form["name"], scale=form["scale"], criteria=form["criteria"])


@pytest.fixture
def invite(club):
    return Invite.objects.create(team=club["a"], role=Role.ARCHER, created_by=club["admin"])
