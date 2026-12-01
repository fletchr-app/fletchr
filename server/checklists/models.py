"""Checklists a team's coaches tick off for an archer over several weeks (specs/design/checklists-and-badges.md, #178)."""

import uuid

from django.conf import settings
from django.db import models

# `sections` of a template and of a list, as stored:
# [{"key": "s1", "title": "Lesson 1", "text": "", "items": [
#     {"key": "i1", "title": "Shooting line", "description": "", "kind": "tick"},
#     {"key": "i2", "title": "Bow", "description": "", "kind": "choice", "options": ["RH", "LH"]},
#     {"key": "i3", "title": "Dominant eye", "description": "", "kind": "choice", "field": "dominant_eye"},
#     {"key": "i4", "title": "Draw length", "description": "", "kind": "value"}]}]
# Keys are made once and never reused within a template, so a list can be compared with the template it came from.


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
