"""Achievements Fletchr awards on its own for what an archer logged (specs/design/achievements.md, #213). Badges a coach
awards are something else (badges app)."""

from django.conf import settings
from django.db import models


class Achievement(models.Model):
    """The user reached it with `session`. Nobody awards or takes one back; a deleted session leaves it (session null)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="achievements")
    key = models.CharField(max_length=40, help_text="An achievement of shared/achievements.json, e.g. `arrows_1000`")
    session = models.ForeignKey("training.TrainingSession", null=True, blank=True, on_delete=models.SET_NULL, related_name="achievements")
    reached_at = models.DateTimeField(help_text="The start of the session that reached it")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["reached_at", "id"]
        constraints = [models.UniqueConstraint(fields=["user", "key"], name="one_achievement_per_key")]

    def __str__(self):
        return f"{self.user} {self.key}"
