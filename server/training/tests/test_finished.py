"""Teammates, friends and strangers see a session once it is finished, or four hours after its start; coaches follow it
live (specs/design/friends.md)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from training.models import OPEN_SESSION_CAP, TrainingSession
from training.tests.test_visibility import add_session


@pytest.fixture
def live(club):
    """A session of archer1 shared with everyone that is still running."""
    owner = club["archer1"]
    owner.profile.visibility = "everyone"
    owner.profile.save()
    s = add_session(owner, "everyone", "S", None)
    TrainingSession.objects.filter(pk=s.pk).update(ended_at=None, started_at=timezone.now() - timedelta(minutes=30))
    return s


def ids(client, url):
    return [r["id"] for r in client.get(url).data["results"]]


@pytest.mark.parametrize("viewer", ["archer2", "b_archer"])  # a teammate, a stranger
def test_a_running_session_is_hidden_from_others(club, client_for, live, viewer):
    c = client_for(club[viewer])
    assert str(live.pk) not in ids(c, "/api/feed/")
    assert str(live.pk) not in ids(c, f"/api/people/{club['archer1'].pk}/sessions/")
    assert c.get(f"/api/sessions/{live.pk}/").status_code == 404
    assert c.put(f"/api/sessions/{live.pk}/thumb/").status_code == 404
    assert c.post(f"/api/sessions/{live.pk}/comments/", {"body": "Hi"}, format="json").status_code == 404


def test_the_coach_and_the_owner_follow_it_live(club, client_for, live):
    assert client_for(club["coach"]).get(f"/api/sessions/{live.pk}/").status_code == 200
    assert client_for(club["archer1"]).get(f"/api/sessions/{live.pk}/").status_code == 200


@pytest.mark.parametrize("change", ["ended", "forgotten"])
def test_it_shows_once_ended_or_four_hours_after_its_start(club, client_for, live, change):
    if change == "ended":
        TrainingSession.objects.filter(pk=live.pk).update(ended_at=timezone.now())
    else:
        TrainingSession.objects.filter(pk=live.pk).update(started_at=timezone.now() - OPEN_SESSION_CAP - timedelta(minutes=1))
    assert str(live.pk) in ids(client_for(club["archer2"]), "/api/feed/")
    assert client_for(club["b_archer"]).get(f"/api/sessions/{live.pk}/").status_code == 200


def test_reopening_hides_it_again(club, client_for, live):
    TrainingSession.objects.filter(pk=live.pk).update(ended_at=timezone.now())
    assert str(live.pk) in ids(client_for(club["archer2"]), "/api/feed/")
    TrainingSession.objects.filter(pk=live.pk).update(ended_at=None)
    assert str(live.pk) not in ids(client_for(club["archer2"]), "/api/feed/")
