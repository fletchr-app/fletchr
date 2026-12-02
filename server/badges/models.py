"""Badges the coaches of a team make and award to archers, e.g. "Platzreife" (specs/design/checklists-and-badges.md, #194).
Achievements Fletchr awards on its own are something else (specs/design/achievements.md)."""

from django.conf import settings
from django.db import models


class Badge(models.Model):
    team = models.ForeignKey("core.Team", on_delete=models.CASCADE, related_name="badges")
    name = models.CharField(max_length=60)
    description = models.CharField(max_length=300, blank=True)
    icon = models.CharField(max_length=40, help_text="An icon of shared/badges.json")
    color = models.CharField(max_length=20, help_text="A colour of shared/badges.json")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return f"{self.team}: {self.name}"


class BadgeAward(models.Model):
    """An archer has the badge. Taking it back deletes the row."""

    badge = models.ForeignKey(Badge, on_delete=models.CASCADE, related_name="awards")
    archer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="badge_awards")
    awarded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["awarded_at", "id"]
        constraints = [models.UniqueConstraint(fields=["badge", "archer"], name="one_award_per_badge")]
