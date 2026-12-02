"""Checklists a team's coaches tick off for an archer over several weeks (specs/design/checklists-and-badges.md, #178)."""

import uuid

from django.conf import settings
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

# `sections` of a template and of a list, as stored:
# [{"key": "s1", "title": "Lesson 1", "text": "", "items": [
#     {"key": "i1", "title": "Shooting line", "description": "", "kind": "tick"},
#     {"key": "i2", "title": "Bow", "description": "", "kind": "choice", "options": ["RH", "LH"]},
#     {"key": "i3", "title": "Dominant eye", "description": "", "kind": "choice", "field": "dominant_eye"},
#     {"key": "i4", "title": "Draw length", "description": "", "kind": "value"}]}]
# Keys are made once and never reused within a template, so a list can be compared with the template it came from.


def document_path(document, filename):
    return f"checklists/{document.team_id}/{document.pk}.pdf"


class ChecklistDocument(models.Model):
    """The club's own PDF on a template (a beginners' booklet, a handout). Lists keep the file they were assigned with, so a
    replaced file stays while a list points to it and goes with the last one (`drop_unused`)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    team = models.ForeignKey("core.Team", on_delete=models.CASCADE, related_name="checklist_documents")
    file = models.FileField(upload_to=document_path, max_length=200)
    name = models.CharField(max_length=150, help_text="The file name as uploaded")
    size = models.PositiveIntegerField(help_text="Bytes")
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.team}: {self.name}"


class ChecklistTemplate(models.Model):
    """A list a team's coaches build once (a course, a licence) and assign to archers."""

    team = models.ForeignKey("core.Team", on_delete=models.CASCADE, related_name="checklist_templates")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    sections = models.JSONField(default=list)
    # Every item key the template ever had, so a removed one is not used for something else.
    used_keys = models.JSONField(default=list)
    # Offered to the coach when every item of a list is answered (#194). Awarding stays the coach's choice.
    badge = models.ForeignKey("badges.Badge", null=True, blank=True, on_delete=models.SET_NULL, related_name="templates")
    pdf = models.ForeignKey(ChecklistDocument, null=True, blank=True, on_delete=models.SET_NULL, related_name="templates")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return f"{self.team}: {self.name}"


class Checklist(models.Model):
    """A template assigned to one archer: a copy of its sections at that moment, so later edits of the template leave it as
    it was. An archer can have several."""

    # The phone gives a list its uid, so assigning it twice makes one.
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    team = models.ForeignKey("core.Team", on_delete=models.CASCADE, related_name="checklists")
    archer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="checklists")
    template = models.ForeignKey(ChecklistTemplate, null=True, blank=True, on_delete=models.SET_NULL, related_name="checklists")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    sections = models.JSONField(default=list)
    pdf = models.ForeignKey(ChecklistDocument, null=True, blank=True, on_delete=models.SET_NULL, related_name="checklists", help_text="The template's PDF when it was assigned")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField(null=True, blank=True, help_text="Set by a coach, also before every item is ticked")

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.name} of {self.archer}"


class ChecklistEntry(models.Model):
    """The answer to one item of a list: ticked, or a choice or value. Who gave it and when is shown on the list."""

    checklist = models.ForeignKey(Checklist, on_delete=models.CASCADE, related_name="entries")
    item = models.CharField(max_length=40)
    done = models.BooleanField(default=False)
    value = models.CharField(max_length=100, blank=True)
    ticked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    ticked_at = models.DateTimeField()

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["checklist", "item"], name="one_entry_per_item")]


class ChecklistNote(models.Model):
    """The two texts of a section of a list: what the coach noticed, and what to work on."""

    checklist = models.ForeignKey(Checklist, on_delete=models.CASCADE, related_name="notes")
    section = models.CharField(max_length=40)
    remarks = models.TextField(blank=True)
    work_on = models.TextField(blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["checklist", "section"], name="one_note_per_section")]


def drop_unused(document_ids):
    """Delete the documents among these that no template and no list points to any more."""
    ids = [d for d in document_ids if d]
    if ids:
        ChecklistDocument.objects.filter(pk__in=ids, templates__isnull=True, checklists__isnull=True).delete()


@receiver(post_delete, sender=ChecklistTemplate)
@receiver(post_delete, sender=Checklist)
def drop_document_of(sender, instance, **kwargs):
    """A template or list deleted, also through a cascade (an account, a team): its PDF goes when nothing else uses it."""
    if instance.pdf_id:
        document_id = instance.pdf_id
        transaction.on_commit(lambda: drop_unused([document_id]))


@receiver(post_delete, sender=ChecklistDocument)
def remove_document_file(sender, instance, **kwargs):
    if instance.file:
        field = instance.file
        transaction.on_commit(lambda: field.storage.delete(field.name))  # not if the deletion is rolled back
