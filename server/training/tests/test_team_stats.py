import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from training.models import End, Shot, TrainingSession, VolumeEntry
from training.team_stats import compute_team_stats

UTC = ZoneInfo("UTC")
BERLIN = ZoneInfo("Europe/Berlin")
NOW = datetime(2026, 3, 11, 12, 0, tzinfo=UTC)  # a Wednesday; the week started on Monday 2026-03-09
MEMBERS = [(2, "ben", False), (1, "Ann", False), (3, "Cy", True)]


def at(day, hour=12, tz=UTC):
    return datetime(2026, 3, day, hour, 0, tzinfo=tz)


def shot(owner, when, value, *, face="wa-40", distance="18.0", miss=False):
    return (owner, when, face, distance, None if miss else value, miss)


def stats(shots=(), volume=(), *, weeks=3, tz=UTC, face=None, distance=None, averages=True, last=None):
    return compute_team_stats(MEMBERS, last or {}, list(shots), list(volume), NOW, tz, weeks, face, distance, averages)


def row(result, name):
    return next(r for r in result["rows"] if r["name"] == name)


def test_weeks_end_with_the_current_one_and_rows_go_by_name():
    r = stats()
    assert [str(w) for w in r["weeks"]] == ["2026-02-23", "2026-03-02", "2026-03-09"]
    assert [x["name"] for x in r["rows"]] == ["Ann", "ben", "Cy"]
    assert all(x["weeks"] == [0, 0, 0] and x["arrows"] == 0 for x in r["rows"])


def test_arrows_count_scored_unscored_and_volume_per_week_and_old_ones_are_left_out():
    shots = [shot(1, at(2), 9), shot(1, at(10), 8), shot(1, at(10), None, face="blank"), shot(1, at(1) - timedelta(days=10), 9)]
    r = stats(shots, volume=[(1, at(3), 30), (2, at(9), 12)])
    assert row(r, "Ann")["weeks"] == [0, 31, 2] and row(r, "Ann")["arrows"] == 33
    assert row(r, "ben")["weeks"] == [0, 0, 12]


def test_the_day_is_taken_in_the_viewers_time_zone():
    late_sunday = datetime(2026, 3, 8, 23, 30, tzinfo=UTC)  # Monday 00:30 in Berlin
    assert row(stats([shot(1, late_sunday, 9)]), "Ann")["weeks"] == [0, 1, 0]
    assert row(stats([shot(1, late_sunday, 9)], tz=BERLIN), "Ann")["weeks"] == [0, 0, 1]


def test_averages_per_week_on_the_face_shot_most_with_a_miss_as_zero():
    shots = [shot(1, at(2), 10), shot(1, at(2), 0, miss=True), shot(1, at(10), 9), shot(1, at(10), None), shot(2, at(10), 6, distance="30.0")]
    r = stats(shots)
    assert (r["face"], r["distance_m"], r["max_value"]) == ("wa-40", "18.0", 10)
    ann = row(r, "Ann")
    assert ann["averages"] == [None, 5.0, 9.0] and ann["average"] == pytest.approx(6.333, abs=1e-3) and ann["scored_arrows"] == 3
    assert row(r, "ben")["averages"] == [None, None, None] and row(r, "ben")["average"] is None
    assert [(c["distance_m"], c["arrows"]) for c in r["choices"]] == [("18.0", 3), ("30.0", 1)]
    chosen = stats(shots, face="wa-40", distance=Decimal("30.0"))
    assert row(chosen, "ben")["averages"] == [None, None, 6.0] and row(chosen, "Ann")["average"] is None


def test_without_the_ranking_switch_there_are_no_averages():
    r = stats([shot(1, at(10), 9)], averages=False, face="wa-40", distance=Decimal("18.0"))
    assert r["face"] is None and r["choices"] == [] and r["max_value"] is None
    assert all(x["averages"] is None and x["average"] is None and x["scored_arrows"] is None for x in r["rows"])
    assert row(r, "Ann")["arrows"] == 1


def test_the_last_session_is_passed_through():
    sid = uuid.uuid4()
    r = stats(last={3: (sid, at(1), "scoring")})
    assert row(r, "Cy")["last_session"] == {"id": sid, "started_at": at(1), "type": "scoring"}
    assert row(r, "Ann")["last_session"] is None


# --- endpoint --------------------------------------------------------------------------------


def url(club):
    return f"/api/teams/{club['a'].pk}/stats/"


def shoot(owner, values, *, ago=timedelta(hours=1), volume=0):
    session = TrainingSession.objects.create(id=uuid.uuid4(), owner=owner, started_at=timezone.now() - ago, type="scoring")
    end = End.objects.create(id=uuid.uuid4(), session=session, index=0, distance_m=18, face="wa-40", arrows_per_end=6)
    for i, v in enumerate(values):
        Shot.objects.create(id=uuid.uuid4(), end=end, index=i, value=v)
    if volume:
        VolumeEntry.objects.create(id=uuid.uuid4(), session=session, distance_m=18, arrow_count=volume)
    return session


def on(club):
    club["a"].show_ranking = True
    club["a"].save()


def test_only_coaches_of_the_team_see_it(client_for, club):
    assert client_for(club["coach"]).get(url(club)).status_code == 200
    assert client_for(club["archer1"]).get(url(club)).status_code == 403
    assert client_for(club["b_admin"]).get(url(club)).status_code == 404
    assert client_for().get(url(club)).status_code == 401


def test_it_lists_arrows_per_week_and_the_last_session(client_for, club):
    session = shoot(club["archer1"], [9, 9, 8], volume=10)
    shoot(club["archer2"], [10], ago=timedelta(weeks=20))  # before the default 12 weeks
    res = client_for(club["coach"]).get(url(club))
    assert res.status_code == 200 and len(res.data["weeks"]) == 12 and res.data["ranking"] is False
    rows = {r["name"]: r for r in res.data["rows"]}
    assert rows["archer1"]["weeks"][-1] == 13 and rows["archer1"]["arrows"] == 13
    assert rows["archer1"]["last_session"]["id"] == str(session.pk) and rows["archer1"]["averages"] is None
    assert rows["archer2"]["arrows"] == 0 and rows["archer2"]["last_session"] is not None
    assert rows["coach"]["arrows"] == 0, "coaches are listed like archers"
    assert res.data["face"] is None and res.data["choices"] == []
    longer = {r["name"]: r for r in client_for(club["coach"]).get(url(club), {"weeks": 26}).data["rows"]}
    assert longer["archer2"]["arrows"] == 1


def test_with_the_ranking_switch_it_has_averages(client_for, club):
    on(club)
    shoot(club["archer1"], [9, 9, 8])
    res = client_for(club["coach"]).get(url(club))
    assert res.data["ranking"] is True and res.data["face"] == "wa-40" and res.data["distance_m"] == "18.0"
    rows = {r["name"]: r for r in res.data["rows"]}
    assert rows["archer1"]["averages"][-1] == pytest.approx(8.667, abs=1e-3)
    assert rows["archer2"]["averages"] == [None] * 12


def test_parameters_are_checked(client_for, club):
    for params in ({"weeks": 0}, {"weeks": 53}, {"weeks": "x"}, {"tz": "Mars/Base"}, {"face": "wa-40"}, {"distance_m": "18"}, {"face": "nope", "distance_m": "18"}):
        assert client_for(club["coach"]).get(url(club), params).status_code == 400, params
