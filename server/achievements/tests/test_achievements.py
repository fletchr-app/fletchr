"""Achievements Fletchr awards on its own (specs/design/achievements.md, #213)."""

import uuid
from datetime import datetime, timedelta, timezone as tz

import pytest

from achievements.models import Achievement
from achievements.rules import award, progress
from core import transfer
from core.models import User
from core.tests.test_friends import show
from training.models import End, Shot, TrainingSession, VolumeEntry

T0 = datetime(2026, 1, 5, 9, 0, tzinfo=tz.utc)


def session(owner, at=T0, kind="scoring", shots=(), face="wa-40", volume=0, visibility="coaches"):
    """A session with one end of `shots` (values; "X" for an X, "M" for a miss) and `volume` unscored arrows."""
    s = TrainingSession.objects.create(id=uuid.uuid4(), owner=owner, started_at=at, ended_at=at + timedelta(hours=1), type=kind, visibility=visibility)
    if shots:
        end = End.objects.create(id=uuid.uuid4(), session=s, index=0, distance_m=18, face=face, arrows_per_end=max(3, len(shots)))
        for i, v in enumerate(shots):
            Shot.objects.create(id=uuid.uuid4(), end=end, index=i, value=10 if v == "X" else 0 if v == "M" else v, is_x=v == "X", is_miss=v == "M")
    if volume:
        VolumeEntry.objects.create(id=uuid.uuid4(), session=s, distance_m=18, arrow_count=volume)
    return s


def keys(user):
    return set(Achievement.objects.filter(user=user).values_list("key", flat=True))


@pytest.fixture
def archer(club):
    return club["archer1"]


# --- the rules ------------------------------------------------------------------------------------------------------


def test_nothing_without_arrows(archer):
    TrainingSession.objects.create(id=uuid.uuid4(), owner=archer, started_at=T0, type="technique")
    assert award(archer.pk) == [] and keys(archer) == set()


def test_counts_reach_their_steps_with_the_session_that_crossed_them(archer):
    first = session(archer, volume=600)
    second = session(archer, at=T0 + timedelta(days=1), shots=[5, 6, 7], volume=400)
    award(archer.pk)
    rows = {a.key: a for a in Achievement.objects.filter(user=archer)}
    assert {"sessions_1", "arrows_1000"} <= set(rows) and "arrows_5000" not in rows
    assert rows["sessions_1"].session_id == first.pk and rows["sessions_1"].reached_at == first.started_at
    assert rows["arrows_1000"].session_id == second.pk  # 600 + 403


def test_ten_sessions(archer):
    for i in range(10):
        session(archer, at=T0 + timedelta(days=30 * i), volume=10)  # far apart: no streak
    award(archer.pk)
    assert keys(archer) == {"sessions_1", "sessions_10"}


def test_first_hits_only_on_wa_faces(archer):
    session(archer, shots=[10, "X", 9], face="wa-field-40")
    session(archer, shots=[10, "X"], face="blank")
    award(archer.pk)
    assert not {"first_gold", "first_ten", "first_x"} & keys(archer)
    session(archer, at=T0 + timedelta(days=1), shots=[9, 8, "M"])
    award(archer.pk)
    assert "first_gold" in keys(archer) and "first_ten" not in keys(archer)
    session(archer, at=T0 + timedelta(days=2), shots=["X"])
    award(archer.pk)
    assert {"first_gold", "first_ten", "first_x"} <= keys(archer)


def test_tournaments(archer):
    session(archer, shots=[5])
    award(archer.pk)
    assert "tournaments_1" not in keys(archer)
    session(archer, at=T0 + timedelta(days=1), kind="competition", shots=[5])
    award(archer.pk)
    assert "tournaments_1" in keys(archer)


def test_a_streak_holds_with_breaks_of_seven_days(archer):
    for week in range(5):  # T0, +7d, ..., +28d: 28 days
        session(archer, at=T0 + timedelta(days=7 * week), volume=10)
    award(archer.pk)
    assert "streak_30" not in keys(archer)
    last = session(archer, at=T0 + timedelta(days=35), volume=10)
    award(archer.pk)
    assert Achievement.objects.get(user=archer, key="streak_30").session_id == last.pk


def test_a_break_longer_than_seven_days_ends_the_streak(archer):
    session(archer, volume=10)
    session(archer, at=T0 + timedelta(days=20), volume=10)
    session(archer, at=T0 + timedelta(days=27, hours=1), volume=10)  # 7 days and an hour after the one before
    session(archer, at=T0 + timedelta(days=33), volume=10)
    award(archer.pk)
    assert "streak_30" not in keys(archer)


def test_one_session_can_reach_several_streak_steps_after_a_late_upload(archer):
    for day in range(0, 63, 3):
        session(archer, at=T0 + timedelta(days=day), volume=10)
    award(archer.pk)
    assert {"streak_30", "streak_60"} <= keys(archer)


def test_progress_and_the_running_streak(archer):
    session(archer, volume=100)
    session(archer, at=T0 + timedelta(days=5), kind="competition", shots=[9, 9])
    now = T0 + timedelta(days=8)
    p = progress(archer.pk, now=now)
    assert (p["sessions"], p["arrows"], p["tournaments"], p["streak_days"]) == (2, 102, 1, 5)
    assert p["streak_since"] == T0 and p["streak_last"] == T0 + timedelta(days=5)
    assert progress(archer.pk, now=T0 + timedelta(days=13))["streak_days"] == 0


def test_award_never_takes_back_and_keeps_the_first_date(archer):
    s = session(archer, shots=["X"])
    award(archer.pk)
    s.delete()
    assert award(archer.pk) == []
    kept = Achievement.objects.get(user=archer, key="first_x")
    assert kept.session_id is None and kept.reached_at == T0


# --- the upload paths -----------------------------------------------------------------------------------------------


def test_an_uploaded_end_awards(archer, client_for):
    client = client_for(archer)
    sid = str(uuid.uuid4())
    client.put(f"/api/sessions/{sid}/", {"started_at": "2026-10-18T09:00:00Z", "type": "scoring"}, format="json")
    body = {"index": 0, "distance_m": "18.0", "face": "wa-122", "arrows_per_end": 3, "shots": [{"id": str(uuid.uuid4()), "x": 0.0, "y": 0.0}]}  # the middle: an X
    assert client.put(f"/api/sessions/{sid}/ends/{uuid.uuid4()}/", body, format="json").status_code == 201
    assert {"sessions_1", "first_gold", "first_ten", "first_x"} <= keys(archer)
    assert set(client.get(f"/api/sessions/{sid}/").data["achievements"]) >= {"sessions_1", "first_x"}


def test_volume_awards(archer, client_for):
    client = client_for(archer)
    sid = str(uuid.uuid4())
    client.put(f"/api/sessions/{sid}/", {"started_at": "2026-10-18T09:00:00Z", "type": "volume"}, format="json")
    client.put(f"/api/sessions/{sid}/volume/{uuid.uuid4()}/", {"distance_m": "18.0", "arrow_count": 1000}, format="json")
    assert {"sessions_1", "arrows_1000"} <= keys(archer)


def test_a_changed_start_awards(archer, client_for):
    """The streak hangs on the starts: moving one closes a gap."""
    client = client_for(archer)
    session(archer, volume=10)
    sid = str(uuid.uuid4())
    client.put(f"/api/sessions/{sid}/", {"started_at": "2026-03-01T09:00:00Z", "type": "volume"}, format="json")
    client.put(f"/api/sessions/{sid}/volume/{uuid.uuid4()}/", {"distance_m": "18.0", "arrow_count": 10}, format="json")
    for day in (7, 14, 21, 28):
        session(archer, at=T0 + timedelta(days=day), volume=10)
    award(archer.pk)
    assert "streak_30" not in keys(archer)
    client.put(f"/api/sessions/{sid}/", {"started_at": "2026-02-06T09:00:00Z", "type": "volume"}, format="json")  # T0 + 32 days
    assert "streak_30" in keys(archer)


def test_own_list_and_progress(archer, client_for):
    s = session(archer, shots=[9])
    award(archer.pk)
    data = client_for(archer).get("/api/me/achievements/").data
    assert {"key": "first_gold", "session": str(s.pk)} in [{"key": a["key"], "session": a["session"]} for a in data["achievements"]]
    assert data["progress"]["sessions"] == 1 and data["progress"]["arrows"] == 1


# --- who sees them --------------------------------------------------------------------------------------------------


def test_the_profile_shows_them_to_whoever_may_open_it(club, archer, client_for):
    session(archer, shots=[9])
    award(archer.pk)
    show(archer, "team")
    mate = client_for(club["archer2"]).get(f"/api/people/{archer.pk}/")
    assert mate.status_code == 200 and [a["key"] for a in mate.data["achievements"]] == ["sessions_1", "first_gold"]
    assert all(a["session"] is None for a in mate.data["achievements"])  # no session ids in someone else's list
    assert client_for(club["b_archer"]).get(f"/api/people/{archer.pk}/").status_code == 404
    own = client_for(archer).get(f"/api/people/{archer.pk}/").data["achievements"]
    assert all(a["session"] for a in own)


def test_the_feed_card_carries_the_sessions_achievements(club, archer, client_for):
    show(archer, "team")
    s = session(archer, shots=["X"], visibility="team")
    award(archer.pk)
    rows = client_for(club["archer2"]).get("/api/feed/").data["results"]
    assert [set(r["achievements"]) for r in rows if r["id"] == str(s.pk)] == [{"sessions_1", "first_gold", "first_ten", "first_x"}]


# --- export, transfer -----------------------------------------------------------------------------------------------


def test_export_has_them(archer, client_for):
    session(archer, shots=[9])
    award(archer.pk)
    from privacy.export import export_user_data

    assert {a["key"] for a in export_user_data(archer)["achievements"]} == {"sessions_1", "first_gold"}


def test_transfer_works_them_out_again_for_the_target(archer):
    session(archer, shots=[9])
    award(archer.pk)
    target = User.objects.create_user("new@gmail.test")
    target.set_unusable_password()
    target.save()
    transfer.transfer_account(archer, target)
    assert keys(archer) == set() and keys(target) == {"sessions_1", "first_gold"}
