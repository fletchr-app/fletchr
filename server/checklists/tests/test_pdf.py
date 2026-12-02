"""The club's PDF on a checklist template (specs/plans/2026-12-01-checklist-pdf.md, #178 stage 3, #209)."""

import uuid
from unittest import mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from checklists.models import ChecklistDocument
from checklists.tests.test_checklists import assign, make_template
from media.files import sign_link

PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def upload(client, template, data=PDF, name="Booklet.pdf"):
    return client.post(f"/api/checklist-templates/{template['id']}/pdf/", {"file": SimpleUploadedFile(name, data)}, format="multipart")


def fetch(client, url_or_document):
    """The file, by the signed link (without sign-in) or by the document id with the client's sign-in."""
    if "/" in str(url_or_document):
        return client.get(url_or_document.replace("http://testserver", ""))
    return client.get(f"/api/checklist-documents/{url_or_document}/file/")


def body(response):
    return b"".join(response.streaming_content)


@pytest.fixture
def coach(club, client_for):
    return client_for(club["coach"])


@pytest.fixture
def template(club, coach):
    return make_template(coach, club["a"])


def stored(document_id):
    document = ChecklistDocument.objects.get(pk=document_id)
    return document.file.storage.exists(document.file.name)


# --- upload --------------------------------------------------------------------------------------------------------------


def test_a_coach_puts_a_pdf_on_a_template(coach, template):
    res = upload(coach, template)
    assert res.status_code == 200, res.data
    pdf = res.data["pdf"]
    assert pdf["name"] == "Booklet.pdf" and pdf["size"] == len(PDF)
    assert "token=" in pdf["url"]
    assert stored(pdf["id"])
    again = coach.get(f"/api/checklist-templates/{template['id']}/")
    assert again.data["pdf"]["id"] == pdf["id"]
    listed = coach.get(f"/api/teams/{template['team']}/checklist-templates/")
    assert listed.data[0]["pdf"]["id"] == pdf["id"]


def test_archers_and_other_teams_cannot_upload(club, client_for, template):
    assert upload(client_for(club["archer1"]), template).status_code == 403
    assert upload(client_for(club["b_admin"]), template).status_code == 404
    assert not ChecklistDocument.objects.exists()


def test_only_a_pdf_and_not_too_large(coach, template):
    res = upload(coach, template, data=b"\xff\xd8\xff not a pdf", name="photo.pdf")
    assert res.status_code == 400 and "file" in res.data
    with mock.patch("checklists.views.MAX_PDF_BYTES", len(PDF) - 1):
        res = upload(coach, template)
    assert res.status_code == 400 and "file" in res.data
    assert not ChecklistDocument.objects.exists()


# --- lists keep their file -------------------------------------------------------------------------------------------------


def test_a_list_gets_the_pdf_and_keeps_it_when_the_template_gets_another(club, coach, template, django_capture_on_commit_callbacks):
    first = upload(coach, template).data["pdf"]
    listed = assign(coach, template, club["archer1"]).data
    assert listed["pdf"]["id"] == first["id"]
    with django_capture_on_commit_callbacks(execute=True):
        second = upload(coach, template, name="New.pdf").data["pdf"]
    assert second["id"] != first["id"]
    assert stored(first["id"])  # the list still has it
    assert coach.get(f"/api/checklists/{listed['uid']}/").data["pdf"]["id"] == first["id"]
    assert assign(coach, template, club["archer2"]).data["pdf"]["id"] == second["id"]
    with django_capture_on_commit_callbacks(execute=True):
        assert coach.delete(f"/api/checklists/{listed['uid']}/").status_code == 204
    assert not ChecklistDocument.objects.filter(pk=first["id"]).exists()


def test_a_replaced_pdf_nobody_uses_goes_with_its_file(coach, template, django_capture_on_commit_callbacks):
    first = upload(coach, template).data["pdf"]
    document = ChecklistDocument.objects.get(pk=first["id"])
    storage, name = document.file.storage, document.file.name
    with django_capture_on_commit_callbacks(execute=True):
        upload(coach, template, name="New.pdf")
    assert not ChecklistDocument.objects.filter(pk=first["id"]).exists()
    assert not storage.exists(name)


def test_removing_the_pdf_from_the_template(club, coach, template, django_capture_on_commit_callbacks):
    pdf = upload(coach, template).data["pdf"]
    listed = assign(coach, template, club["archer1"]).data
    with django_capture_on_commit_callbacks(execute=True):
        res = coach.delete(f"/api/checklist-templates/{template['id']}/pdf/")
    assert res.status_code == 200 and res.data["pdf"] is None
    assert stored(pdf["id"])  # the list keeps it
    assert assign(coach, template, club["archer2"]).data["pdf"] is None
    assert coach.get(f"/api/checklists/{listed['uid']}/").data["pdf"]["id"] == pdf["id"]


def test_deleting_a_template_keeps_the_pdf_while_lists_use_it(club, coach, template, django_capture_on_commit_callbacks):
    pdf = upload(coach, template).data["pdf"]
    listed = assign(coach, template, club["archer1"]).data
    with django_capture_on_commit_callbacks(execute=True):
        coach.delete(f"/api/checklist-templates/{template['id']}/")
    assert stored(pdf["id"])
    with django_capture_on_commit_callbacks(execute=True):
        coach.delete(f"/api/checklists/{listed['uid']}/")
    assert not ChecklistDocument.objects.filter(pk=pdf["id"]).exists()


def test_deleting_a_template_without_lists_deletes_the_pdf(coach, template, django_capture_on_commit_callbacks):
    pdf = upload(coach, template).data["pdf"]
    with django_capture_on_commit_callbacks(execute=True):
        coach.delete(f"/api/checklist-templates/{template['id']}/")
    assert not ChecklistDocument.objects.filter(pk=pdf["id"]).exists()


def test_deleting_the_archer_deletes_a_pdf_only_their_list_had(club, coach, template, django_capture_on_commit_callbacks):
    pdf = upload(coach, template).data["pdf"]
    assign(coach, template, club["archer1"])
    with django_capture_on_commit_callbacks(execute=True):
        coach.delete(f"/api/checklist-templates/{template['id']}/pdf/")
    assert stored(pdf["id"])
    with django_capture_on_commit_callbacks(execute=True):
        club["archer1"].delete()
    assert not ChecklistDocument.objects.filter(pk=pdf["id"]).exists()


# --- reading ---------------------------------------------------------------------------------------------------------------


def test_who_may_read_the_pdf(club, client_for, coach, template):
    pdf = upload(coach, template).data["pdf"]
    listed = assign(coach, template, club["archer1"]).data
    res = fetch(client_for(), pdf["url"])  # the coach's link opens without sign-in, as a new browser tab
    assert res.status_code == 200 and res["Content-Type"] == "application/pdf"
    assert body(res) == PDF
    assert res["Content-Disposition"].startswith("inline")
    assert fetch(coach, pdf["id"]).status_code == 200
    assert fetch(client_for(club["admin"]), pdf["id"]).status_code == 200  # a coach role of the team
    archer = client_for(club["archer1"])
    assert fetch(archer, pdf["id"]).status_code == 200
    archer_url = archer.get(f"/api/checklists/{listed['uid']}/").data["pdf"]["url"]
    assert fetch(client_for(), archer_url).status_code == 200
    assert fetch(client_for(club["archer2"]), pdf["id"]).status_code == 404  # no list with it
    assert fetch(client_for(club["b_admin"]), pdf["id"]).status_code == 404
    assert fetch(client_for(), f"/api/checklist-documents/{pdf['id']}/file/").status_code == 404


def test_a_token_is_for_one_user_and_one_file_and_expires(club, client_for, coach, template):
    pdf = upload(coach, template).data["pdf"]
    stranger = sign_link(pdf["id"], club["b_admin"].pk)
    assert fetch(client_for(), f"/api/checklist-documents/{pdf['id']}/file/?token={stranger}").status_code == 404
    other = sign_link(uuid.uuid4(), club["coach"].pk)
    assert fetch(client_for(), f"/api/checklist-documents/{pdf['id']}/file/?token={other}").status_code == 404
    with override_settings(MEDIA_LINK_SECONDS=-1):
        assert fetch(client_for(), pdf["url"]).status_code == 404


def test_an_archer_who_left_the_team_keeps_reading_their_list_pdf(club, client_for, coach, template):
    pdf = upload(coach, template).data["pdf"]
    assign(coach, template, club["archer1"])
    club["archer1"].memberships.all().delete()
    assert fetch(client_for(club["archer1"]), pdf["id"]).status_code == 200  # their own list stays theirs
