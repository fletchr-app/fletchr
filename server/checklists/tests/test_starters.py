"""Checklists that ship with Fletchr (#202): offered for a new checklist, saved as the team's own."""

from checklists.starters import starters


def test_fletchr_offers_the_beginners_course(club, client_for):
    res = client_for(club["archer1"]).get("/api/checklist-starters/")
    assert res.status_code == 200 and [s["key"] for s in res.data] == ["beginners"]
    course = res.data[0]
    assert [s["title"].split(":")[0] for s in course["sections"]][::3] == ["Lesson 1", "Lesson 2", "Lesson 5"]
    fields = [i["field"] for s in course["sections"] for i in s["items"] if "field" in i]
    assert fields == ["dominant_eye", "dominant_hand"]
    assert all("key" not in s and all("key" not in i for i in s["items"]) for s in course["sections"])  # the team's copy gets its own


def test_the_offered_checklists_need_an_account(client_for):
    assert client_for().get("/api/checklist-starters/").status_code == 401


def test_a_coach_saves_the_course_as_the_teams_own_in_german(club, client_for):
    c = client_for(club["coach"])
    course = c.get("/api/checklist-starters/", HTTP_ACCEPT_LANGUAGE="de").data[0]
    assert course["name"] == "Anfängerkurs" and course["sections"][1]["title"] == "Stunde 1: Sicherheitsregeln"
    body = {k: course[k] for k in ("name", "description", "sections")}
    res = c.post(f"/api/teams/{club['a'].pk}/checklist-templates/", body, format="json")
    assert res.status_code == 201, res.data
    assert len(res.data["sections"]) == len(course["sections"]) and sum(len(s["items"]) for s in res.data["sections"]) == 47


def test_every_text_of_the_course_has_a_german_one():
    from django.utils import translation

    def texts(course):
        out = [course["name"], course["description"]]
        for s in course["sections"]:
            out += [s["title"], s["text"]] + [x for i in s["items"] for x in (i["title"], i["description"], *i["options"])]
        return out

    with translation.override("en"):
        en = texts(starters()[0])
    with translation.override("de"):
        de = texts(starters()[0])
    same = {a for a, b in zip(en, de) if a and a == b}
    assert same <= {'28"', '30"', '32"', '33"', "Tab"}, same
