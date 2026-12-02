"""Checklists a team's coaches tick off for an archer (specs/design/checklists-and-badges.md, #178)."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from checklists.models import Checklist, ChecklistEntry
from core.models import User

BOOKLET = {
    "name": "New archers",
    "description": "Until they may shoot on their own",
    "sections": [
        {
            "title": "Lesson 1",
            "text": "",
            "items": [
                {"title": "Shooting line", "kind": "tick"},
                {"title": "Bow", "kind": "choice", "options": ["RH", "LH"]},
                {"title": "Dominant eye", "kind": "choice", "field": "dominant_eye"},
            ],
        },
        {"title": "Lesson 4", "text": "Measure the arrows", "items": [{"title": "Draw length", "kind": "value"}]},
    ],
}


def make_template(client, team):
    res = client.post(f"/api/teams/{team.pk}/checklist-templates/", BOOKLET, format="json")
    assert res.status_code == 201, res.data
    return res.data


def keys(template):
    return [i["key"] for s in template["sections"] for i in s["items"]]


def assign(client, template, archer, uid=None):
    return client.put(f"/api/checklists/{uid or uuid.uuid4()}/", {"template": template["id"], "archer": archer.pk}, format="json")


@pytest.fixture
def booklet(club, client_for):
    coach = client_for(club["coach"])
    template = make_template(coach, club["a"])
    res = assign(coach, template, club["archer1"])
    assert res.status_code == 201, res.data
    return {"template": template, "list": res.data, "coach": coach}


# --- templates -------------------------------------------------------------------------------------------------------


def test_a_template_gets_keys_and_keeps_them(club, client_for, booklet):
    template = booklet["template"]
    assert keys(template) == ["shooting_line", "bow", "dominant_eye", "draw_length"]
    assert template["sections"][0]["items"][2]["options"] == ["right", "left"]
    changed = {**BOOKLET, "sections": [{**template["sections"][0], "items": template["sections"][0]["items"][:1]}]}
    res = booklet["coach"].put(f"/api/checklist-templates/{template['id']}/", changed, format="json")
    assert res.status_code == 200 and keys(res.data) == ["shooting_line"]
    # A removed key is not given to a new item with the same title.
    again = {**BOOKLET, "sections": [{**res.data["sections"][0], "items": [*res.data["sections"][0]["items"], {"title": "Bow", "kind": "tick"}]}]}
    assert keys(booklet["coach"].put(f"/api/checklist-templates/{template['id']}/", again, format="json").data) == ["shooting_line", "bow_2"]


def test_a_key_the_template_never_had_is_refused(club, client_for, booklet):
    bad = {**BOOKLET, "sections": [{"key": "made_up", "title": "X", "items": []}]}
    assert booklet["coach"].put(f"/api/checklist-templates/{booklet['template']['id']}/", bad, format="json").status_code == 400


def test_a_choice_needs_two_options(club, client_for):
    bad = {"name": "X", "sections": [{"title": "S", "items": [{"title": "Pick", "kind": "choice", "options": ["only"]}]}]}
    assert client_for(club["coach"]).post(f"/api/teams/{club['a'].pk}/checklist-templates/", bad, format="json").status_code == 400


@pytest.mark.parametrize("who", ["archer1", "b_admin"])
def test_only_the_team_coaches_handle_templates(club, client_for, booklet, who):
    c = client_for(club[who])
    assert c.get(f"/api/teams/{club['a'].pk}/checklist-templates/").status_code in (403, 404)
    assert c.post(f"/api/teams/{club['a'].pk}/checklist-templates/", BOOKLET, format="json").status_code in (403, 404)
    assert c.get(f"/api/checklist-templates/{booklet['template']['id']}/").status_code in (403, 404)


# --- assigning ---------------------------------------------------------------------------------------------------------


def test_assigning_copies_the_template(club, client_for, booklet):
    template = booklet["template"]
    booklet["coach"].put(f"/api/checklist-templates/{template['id']}/", {**BOOKLET, "name": "Renamed", "sections": []}, format="json")
    got = booklet["coach"].get(f"/api/checklists/{booklet['list']['uid']}/").data
    assert got["name"] == "New archers" and got["total"] == 4 and got["done"] == 0
    # Deleting the template leaves the list.
    booklet["coach"].delete(f"/api/checklist-templates/{template['id']}/")
    assert booklet["coach"].get(f"/api/checklists/{booklet['list']['uid']}/").data["template"] is None


def test_assigning_twice_with_one_uid_makes_one_list_and_an_archer_can_have_several(club, client_for, booklet):
    uid = booklet["list"]["uid"]
    assert assign(booklet["coach"], booklet["template"], club["archer1"], uid).status_code == 200
    assert assign(booklet["coach"], booklet["template"], club["archer1"]).status_code == 201
    assert Checklist.objects.filter(archer=club["archer1"]).count() == 2


def test_only_a_coach_of_the_archer_assigns(club, client_for, booklet):
    assert assign(client_for(club["archer2"]), booklet["template"], club["archer1"]).status_code == 403
    assert assign(client_for(club["b_admin"]), booklet["template"], club["archer1"]).status_code == 403
    assert assign(booklet["coach"], booklet["template"], club["b_archer"]).status_code == 403


def test_a_profile_without_an_account_gets_a_list(club, client_for, booklet, join):
    from core.models import Role

    kid = User.objects.create_managed(name="Kid")
    join(kid, club["a"], Role.ARCHER)
    assert assign(booklet["coach"], booklet["template"], kid).status_code == 201


# --- ticking -------------------------------------------------------------------------------------------------------------


def entry(client, checklist, item, **body):
    return client.put(f"/api/checklists/{checklist['uid']}/entries/{item}/", body, format="json")


def test_a_tick_keeps_who_and_when_and_can_be_taken_back(club, client_for, booklet):
    res = entry(booklet["coach"], booklet["list"], "shooting_line", done=True)
    assert res.status_code == 200
    row = res.data["entries"][0]
    assert row["done"] and row["ticked_by_name"] == "coach" and res.data["done"] == 1
    assert entry(booklet["coach"], booklet["list"], "shooting_line", done=False).data["entries"] == []


def test_a_time_from_the_phone_is_kept_but_never_in_the_future(club, client_for, booklet):
    earlier = timezone.now() - timedelta(hours=2)
    entry(booklet["coach"], booklet["list"], "shooting_line", done=True, ticked_at=earlier.isoformat())
    assert abs(ChecklistEntry.objects.get().ticked_at - earlier) < timedelta(seconds=1)
    entry(booklet["coach"], booklet["list"], "shooting_line", done=True, ticked_at=(timezone.now() + timedelta(days=1)).isoformat())
    assert ChecklistEntry.objects.get().ticked_at <= timezone.now()


def test_a_choice_and_a_value(club, client_for, booklet):
    assert entry(booklet["coach"], booklet["list"], "bow", value="XX").status_code == 400
    res = entry(booklet["coach"], booklet["list"], "bow", value="LH")
    res = entry(booklet["coach"], booklet["list"], "draw_length", value="27.5 in")
    values = {e["item"]: e["value"] for e in res.data["entries"]}
    assert values == {"bow": "LH", "draw_length": "27.5 in"} and res.data["done"] == 2


def test_a_profile_field_writes_the_profile(club, client_for, booklet):
    res = entry(booklet["coach"], booklet["list"], "dominant_eye", value="left")
    assert res.data["entries"][0]["value"] == "left"
    club["archer1"].profile.refresh_from_db()
    assert club["archer1"].profile.dominant_eye == "left"


def test_an_unknown_item_is_404(club, client_for, booklet):
    assert entry(booklet["coach"], booklet["list"], "nope", done=True).status_code == 404


def test_section_texts(club, client_for, booklet):
    url = f"/api/checklists/{booklet['list']['uid']}/notes/lesson_1/"
    res = booklet["coach"].put(url, {"remarks": "Calm", "work_on": "Anchor"}, format="json")
    assert res.data["notes"][0]["work_on"] == "Anchor"
    assert booklet["coach"].put(url, {"remarks": "", "work_on": ""}, format="json").data["notes"] == []
    assert booklet["coach"].put(f"/api/checklists/{booklet['list']['uid']}/notes/nope/", {}, format="json").status_code == 404


def test_finish_and_open_again(club, client_for, booklet):
    url = f"/api/checklists/{booklet['list']['uid']}/"
    assert booklet["coach"].patch(url, {"finished": True}, format="json").data["finished_at"] is not None
    assert booklet["coach"].patch(url, {"finished": False}, format="json").data["finished_at"] is None


# --- the copy on the phone (offline ticking) ------------------------------------------------------------------------------


def test_a_repeated_tick_changes_nothing(club, client_for, booklet):
    at = "2026-11-30T10:00:00Z"
    first = entry(booklet["coach"], booklet["list"], "shooting_line", done=True, ticked_at=at).data
    again = entry(booklet["coach"], booklet["list"], "shooting_line", done=True, ticked_at=at).data
    assert first["entries"] == again["entries"] and ChecklistEntry.objects.count() == 1


def test_two_coaches_tick_different_items(club, client_for, booklet):
    entry(booklet["coach"], booklet["list"], "shooting_line", done=True)
    res = entry(client_for(club["admin"]), booklet["list"], "bow", value="RH")
    assert {e["item"]: e["ticked_by_name"] for e in res.data["entries"]} == {"shooting_line": "coach", "bow": "admin"}


def test_lists_changed_after(club, client_for, booklet):
    url = "/api/checklists/?updated_after="
    stamp = booklet["list"]["updated_at"]
    assert booklet["coach"].get(url + stamp.replace("+00:00", "Z")).data == []
    entry(booklet["coach"], booklet["list"], "shooting_line", done=True)
    assert [c["uid"] for c in booklet["coach"].get(url + stamp.replace("+00:00", "Z")).data] == [booklet["list"]["uid"]]
    assert booklet["coach"].get(url + "yesterday").status_code == 400


def test_the_templates_of_all_coached_teams(club, client_for, booklet):
    assert [t["id"] for t in booklet["coach"].get("/api/checklist-templates/").data] == [booklet["template"]["id"]]
    assert client_for(club["archer1"]).get("/api/checklist-templates/").data == []
    assert client_for(club["b_admin"]).get("/api/checklist-templates/").data == []


def test_a_deleted_list_is_gone_for_everyone_with_a_copy(club, client_for, booklet):
    uid = booklet["list"]["uid"]
    assert booklet["coach"].delete(f"/api/checklists/{uid}/").status_code == 204
    for who in ("coach", "admin", "archer1"):
        assert [g["uid"] for g in client_for(club[who]).get("/api/gone/?kind=checklist").data] == [uid]
    assert client_for(club["archer2"]).get("/api/gone/?kind=checklist").data == []


def test_writes_waiting_for_a_deleted_list_are_410(club, client_for, booklet):
    uid = booklet["list"]["uid"]
    booklet["coach"].delete(f"/api/checklists/{uid}/")
    admin = client_for(club["admin"])
    assert entry(admin, booklet["list"], "shooting_line", done=True).status_code == 410
    assert admin.put(f"/api/checklists/{uid}/notes/lesson_1/", {"remarks": "x"}, format="json").status_code == 410
    assert admin.patch(f"/api/checklists/{uid}/", {"finished": True}, format="json").status_code == 410
    # Assigning again under the same uid does not bring it back.
    assert assign(booklet["coach"], booklet["template"], club["archer1"], uid).status_code == 410
    # Somebody who never could read it is not told it existed.
    assert entry(client_for(club["b_admin"]), booklet["list"], "shooting_line", done=True).status_code == 404


# --- who reads and writes ------------------------------------------------------------------------------------------------


def test_the_archer_reads_their_lists_but_changes_nothing(club, client_for, booklet):
    me = client_for(club["archer1"])
    assert [c["uid"] for c in me.get(f"/api/checklists/?archer={club['archer1'].pk}").data] == [booklet["list"]["uid"]]
    assert me.get(f"/api/checklists/{booklet['list']['uid']}/").status_code == 200
    assert entry(me, booklet["list"], "shooting_line", done=True).status_code == 403
    assert me.delete(f"/api/checklists/{booklet['list']['uid']}/").status_code == 403


@pytest.mark.parametrize("who", ["archer2", "b_admin", "b_archer"])
def test_others_see_nothing(club, client_for, booklet, who):
    c = client_for(club[who])
    assert c.get("/api/checklists/").data == []
    assert c.get(f"/api/checklists/{booklet['list']['uid']}/").status_code == 404
    assert entry(c, booklet["list"], "shooting_line", done=True).status_code == 404


def test_every_coach_of_the_team_ticks(club, client_for, booklet):
    assert entry(client_for(club["admin"]), booklet["list"], "shooting_line", done=True).data["entries"][0]["ticked_by_name"] == "admin"


def test_a_coach_who_left_loses_access_but_keeps_their_name(club, client_for, booklet):
    from core.models import TeamMember

    entry(booklet["coach"], booklet["list"], "shooting_line", done=True)
    TeamMember.objects.filter(user=club["coach"]).delete()
    assert booklet["coach"].get(f"/api/checklists/{booklet['list']['uid']}/").status_code == 404
    got = client_for(club["archer1"]).get(f"/api/checklists/{booklet['list']['uid']}/").data
    assert got["entries"][0]["ticked_by_name"] == "coach"


def test_the_team_grid_lists_by_template(club, client_for, booklet):
    assign(booklet["coach"], booklet["template"], club["archer2"])
    got = booklet["coach"].get(f"/api/checklists/?template={booklet['template']['id']}").data
    assert sorted(c["archer_name"] for c in got) == ["archer1", "archer2"]


def test_the_lists_go_with_the_archer_and_into_the_export(club, client_for, booklet):
    entry(booklet["coach"], booklet["list"], "shooting_line", done=True)
    data = client_for(club["archer1"]).post("/api/me/export/", {"password": "correct-horse-battery"}, format="json").data
    lists = data["checklists"]
    assert lists[0]["name"] == "New archers" and lists[0]["sections"][0]["items"][0]["done"] is True
    club["archer1"].delete()
    assert not Checklist.objects.exists()
