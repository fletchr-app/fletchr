"""Exercises a coach gives archers, ticked off by the archer (specs/design/homework.md, #177)."""

import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Homework(models.Model):
    """One archer's homework. Given to several archers at once, each has a row and all share the `group`."""

    # The phone makes both ids, so giving it twice makes one.
    uid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    group = models.UUIDField(db_index=True)
    team = models.ForeignKey("core.Team", on_delete=models.CASCADE, related_name="homework")
    archer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="homework")
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    link = models.URLField(max_length=500, blank=True)
    starts_on = models.DateField(help_text="The day it was given; the weeks of repeating homework count from here")
    due_on = models.DateField(null=True, blank=True, help_text="The last day; repeating homework always has one")
    per_week = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(7)], help_text="On how many days a week; empty: to do once"
    )
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.title} for {self.archer}"


class HomeworkTick(models.Model):
    """Done on this day. At most one a day; homework to do once has one at all."""

    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, related_name="ticks")
    day = models.DateField()
    comment = models.CharField(max_length=1000, blank=True)
    ticked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    ticked_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["day"]
        constraints = [models.UniqueConstraint(fields=["homework", "day"], name="one_homework_tick_per_day")]
