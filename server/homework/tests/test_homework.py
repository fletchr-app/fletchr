"""Homework coaches give their archers (specs/design/homework.md, #177)."""

import uuid
from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone

from core.models import Profile, Role, TeamMember, User
from homework.models import Homework, HomeworkTick
from privacy.tests.test_delete_data import PASSWORD
from push import fcm, notify
from push.models import Device
from push.tests.test_push import FakeSession


def day(n=0):
    return (timezone.localdate() + timedelta(days=n)).isoformat()


def body(team, *archers, **changes):
    return {
        "team": team.pk, "archers": [{"uid": str(uuid.uuid4()), "archer": a.pk} for a in archers],
        "title": "30 arrows", "description": "At 18 m", "link": "", "starts_on": day(-3), "due_on": day(10), "per_week": None, **changes,
    }


def give(client, data, group=None):
    return client.put(f"/api/homework/groups/{group or uuid.uuid4()}/", data, format="json")


@pytest.fixture
def given(club, client_for):
    res = give(client_for(club["coach"]), body(club["a"], club["archer1"], club["archer2"]))
    assert res.status_code == 200, res.data
    return {h["archer"]: h for h in res.data}


@pytest.fixture
def mine(club, given):
    return given[club["archer1"].pk]


def tick(client, homework, n=0, **data):
    return client.put(f"/api/homework/{homework['uid']}/ticks/{day(n)}/", data, format="json")


def uids(res):
    assert res.status_code == 200, res.data
    return {h["uid"] for h in res.data}


# --- giving ----------------------------------------------------------------------------------------------------------


def test_each_archer_gets_their_own(club, client_for, given):
    assert set(given) == {club["archer1"].pk, club["archer2"].pk}
    assert len({h["group"] for h in given.values()}) == 1
    assert uids(client_for(club["archer1"]).get("/api/homework/")) == {given[club["archer1"].pk]["uid"]}
    assert len(uids(client_for(club["admin"]).get("/api/homework/"))) == 2
    assert uids(client_for(club["b_admin"]).get("/api/homework/")) == set()


def test_giving_it_twice_makes_one(club, client_for):
    coach, group, data = client_for(club["coach"]), uuid.uuid4(), body(club["a"], club["archer1"])
    assert uids(give(coach, data, group)) == uids(give(coach, data, group))
    assert Homework.objects.count() == 1


def test_archers_of_another_team_are_left_out(club, client_for):
    res = give(client_for(club["coach"]), body(club["a"], club["archer1"], club["b_archer"]))
    assert [h["archer"] for h in res.data] == [club["archer1"].pk]
    assert give(client_for(club["coach"]), body(club["a"], club["b_archer"])).status_code == 403
    assert give(client_for(club["archer1"]), body(club["a"], club["archer2"])).status_code == 403


def test_a_coach_of_another_team_cannot_add_to_a_group(club, client_for, mine):
    assert give(client_for(club["b_admin"]), body(club["b"], club["b_archer"]), mine["group"]).status_code == 404


@pytest.mark.parametrize("bad", [
    {"title": " "}, {"link": "http://x.test"}, {"link": "javascript:alert(1)"}, {"due_on": day(-5)}, {"per_week": 3, "due_on": None}, {"per_week": 8}, {"archers": []},
])
def test_what_is_refused(club, client_for, bad):
    assert give(client_for(club["coach"]), body(club["a"], club["archer1"], **bad)).status_code == 400


# --- ticking ---------------------------------------------------------------------------------------------------------


def test_the_archer_ticks_and_the_coach_sees_it(club, client_for, mine):
    res = tick(client_for(club["archer1"]), mine, comment="Went well")
    assert res.status_code == 200 and [(t["day"], t["comment"]) for t in res.data["ticks"]] == [(day(), "Went well")]
    seen = client_for(club["coach"]).get(f"/api/homework/{mine['uid']}/").data
    assert seen["ticks"][0]["comment"] == "Went well" and seen["updated_at"] > mine["updated_at"]
    for _ in range(2):  # safe to repeat
        assert client_for(club["archer1"]).delete(f"/api/homework/{mine['uid']}/ticks/{day()}/").data["ticks"] == []


def test_homework_to_do_once_has_one_tick_and_repeating_one_a_day(club, client_for, mine):
    archer = client_for(club["archer1"])
    tick(archer, mine, -1)
    assert [t["day"] for t in tick(archer, mine).data["ticks"]] == [day()]
    weekly = give(client_for(club["coach"]), body(club["a"], club["archer1"], per_week=3)).data[0]
    for n in (-1, 0, 0):
        res = tick(archer, weekly, n)
    assert [t["day"] for t in res.data["ticks"]] == [day(-1), day()]


def test_only_the_archer_ticks(club, client_for, mine):
    assert tick(client_for(club["coach"]), mine).status_code == 403
    assert tick(client_for(club["archer2"]), mine).status_code == 404


def test_the_coach_ticks_for_an_archer_without_an_account(club, client_for):
    managed = User.objects.create_user("managed@a.test", None, is_managed=True)
    TeamMember.objects.create(team=club["a"], user=managed, role=Role.ARCHER)
    theirs = give(client_for(club["coach"]), body(club["a"], managed)).data[0]
    assert theirs["archer_managed"] and tick(client_for(club["coach"]), theirs).status_code == 200


def test_days_outside_the_homework_are_refused(club, client_for, mine):
    archer = client_for(club["archer1"])
    assert tick(archer, mine, -4).status_code == 400
    assert tick(archer, mine, 2).status_code == 400
    assert tick(archer, mine, 1).status_code == 200  # a phone in a time zone ahead
    assert archer.put(f"/api/homework/{mine['uid']}/ticks/2026-02-31/", {}, format="json").status_code == 404
    late = give(client_for(club["coach"]), body(club["a"], club["archer1"], due_on=day(-1))).data[0]
    assert tick(archer, late).status_code == 200  # late, but done
    over = give(client_for(club["coach"]), body(club["a"], club["archer1"], due_on=day(-1), per_week=1)).data[0]
    assert tick(archer, over).status_code == 400


# --- changing and withdrawing ----------------------------------------------------------------------------------------


def test_changing_one_or_all(club, client_for, mine):
    coach = client_for(club["coach"])
    assert coach.patch(f"/api/homework/{mine['uid']}/", {"title": "Only you", "due_on": day(5)}, format="json").data["title"] == "Only you"
    assert set(Homework.objects.values_list("title", flat=True)) == {"Only you", "30 arrows"}
    res = coach.patch(f"/api/homework/groups/{mine['group']}/", {"title": "All"}, format="json")
    assert [(h["title"], h["due_on"]) for h in res.data] == [("All", None)] * 2
    for url in (f"/api/homework/{mine['uid']}/", f"/api/homework/groups/{mine['group']}/"):
        assert client_for(club["archer1"]).patch(url, {"title": "X"}, format="json").status_code == 403
        assert client_for(club["archer1"]).delete(url).status_code == 403
        assert client_for(club["b_admin"]).patch(url, {"title": "X"}, format="json").status_code == 404


def test_withdrawn_homework_is_gone_for_phones_and_not_made_again(club, client_for):
    coach, archer, group, data = client_for(club["coach"]), client_for(club["archer1"]), uuid.uuid4(), body(club["a"], club["archer1"], club["archer2"])
    given = give(coach, data, group).data
    mine = next(h for h in given if h["archer"] == club["archer1"].pk)
    assert coach.delete(f"/api/homework/{mine['uid']}/").status_code == 204
    assert tick(archer, mine).status_code == 410
    assert [g["uid"] for g in archer.get("/api/gone/?kind=homework").data] == [mine["uid"]]
    assert [h["archer"] for h in give(coach, data, group).data] == [club["archer2"].pk]
    assert coach.delete(f"/api/homework/groups/{group}/").status_code == 204
    assert give(coach, data, group).status_code == 410 and not Homework.objects.exists()


def test_an_archer_who_left_keeps_their_homework(club, client_for, mine):
    TeamMember.objects.filter(user=club["archer1"]).delete()
    assert tick(client_for(club["archer1"]), mine).status_code == 200
    assert client_for(club["coach"]).get(f"/api/homework/{mine['uid']}/").status_code == 404


# --- the copy on the phone -------------------------------------------------------------------------------------------


def test_old_homework_is_only_in_the_archers_full_list(club, client_for, mine):
    archer = client_for(club["archer1"])
    long_ago = timezone.localdate() - timedelta(days=100)
    common = {"group": uuid.uuid4(), "team": club["a"], "archer": club["archer1"], "starts_on": long_ago - timedelta(days=9)}
    done = Homework.objects.create(title="Done", **common)
    HomeworkTick.objects.create(homework=done, day=long_ago)
    Homework.objects.create(title="Ended", due_on=long_ago, per_week=2, **common)
    Homework.objects.create(title="Overdue", due_on=long_ago, **common)
    assert {h["title"] for h in archer.get("/api/homework/").data} == {"30 arrows", "Overdue"}
    assert len(archer.get(f"/api/homework/?archer={club['archer1'].pk}").data) == 4


def test_only_what_changed(club, client_for, given, mine):
    after = max(h["updated_at"] for h in given.values())
    tick(client_for(club["archer1"]), mine)
    assert uids(client_for(club["coach"]).get("/api/homework/", {"updated_after": after})) == {mine["uid"]}


# --- push ------------------------------------------------------------------------------------------------------------


@pytest.fixture
def firebase(monkeypatch, settings, club):
    monkeypatch.setattr(transaction, "on_commit", lambda function: function())
    settings.FCM_CREDENTIALS = "/run/secrets/fcm.json"
    session = FakeSession()
    monkeypatch.setattr(fcm, "client", lambda: (session, "fletchr-test"))
    for who in ("archer1", "archer2"):
        Device.objects.create(user=club[who], token=who, app_id="de.fletchr.app", language="en")
    return session


def test_every_archer_hears_once_without_the_text(club, client_for, firebase):
    coach, group, data = client_for(club["coach"]), uuid.uuid4(), body(club["a"], club["archer1"], club["archer2"])
    for _ in range(2):
        give(coach, data, group)
    assert {(m["token"], m["data"]["homework"]) for m in firebase.sent} == {("archer1", data["archers"][0]["uid"]), ("archer2", data["archers"][1]["uid"])}
    assert len(firebase.sent) == 2 and "30 arrows" not in str(firebase.sent)


def test_the_switch_turns_it_off(club, client_for, firebase):
    Profile.objects.filter(user=club["archer1"]).update(push_homework=False)
    give(client_for(club["coach"]), body(club["a"], club["archer1"], club["archer2"]))
    assert [m["token"] for m in firebase.sent] == ["archer2"]


def test_a_slow_firebase_does_not_hold_up_the_coach_for_each_archer(club, client_for, firebase, monkeypatch):
    monkeypatch.setattr(notify, "GROUP_BUDGET_S", -1)
    assert give(client_for(club["coach"]), body(club["a"], club["archer1"], club["archer2"])).status_code == 200
    assert firebase.sent == []


# --- export ----------------------------------------------------------------------------------------------------------


def test_the_export_has_the_homework(club, client_for, mine):
    archer = client_for(club["archer1"])
    tick(archer, mine, comment="Went well")
    res = archer.post("/api/me/export/", {"password": PASSWORD}, format="json")
    assert [(h["title"], h["given_by"], h["done_on"]) for h in res.json()["homework"]] == [("30 arrows", "coach", [{"day": day(), "comment": "Went well"}])]
