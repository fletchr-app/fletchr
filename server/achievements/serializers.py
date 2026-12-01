from rest_framework import serializers

from .models import Achievement


class AchievementSerializer(serializers.Serializer):
    key = serializers.CharField(help_text="An achievement of shared/achievements.json, e.g. `arrows_1000`")
    reached_at = serializers.DateTimeField(help_text="The start of the session that reached it")
    session = serializers.UUIDField(allow_null=True, help_text="The session that reached it; null when it was deleted or the list is someone else's")


class ProgressSerializer(serializers.Serializer):
    sessions = serializers.IntegerField(help_text="Sessions with at least one arrow")
    arrows = serializers.IntegerField()
    tournaments = serializers.IntegerField()
    streak_days = serializers.IntegerField(help_text="Days from the first to the last session of the running streak; 0 when there is none")
    streak_since = serializers.DateTimeField(allow_null=True)
    streak_last = serializers.DateTimeField(allow_null=True, help_text="The next session keeps the streak when it starts within `streak_gap_hours` of this")


class OwnAchievementsSerializer(serializers.Serializer):
    achievements = AchievementSerializer(many=True, help_text="Oldest first")
    progress = ProgressSerializer()


def listed(user_id, sessions=True) -> list[dict]:
    """The user's achievements, oldest first; without the session ids for someone else's list."""
    return [
        {"key": a.key, "reached_at": a.reached_at, "session": a.session_id if sessions else None}
        for a in Achievement.objects.filter(user_id=user_id)
    ]


def by_session(session_ids) -> dict:
    """{session id: [key, ...]} for these sessions, in the order of the catalogue's reaching."""
    out = {}
    for session_id, key in Achievement.objects.filter(session_id__in=list(session_ids)).values_list("session_id", "key"):
        out.setdefault(session_id, []).append(key)
    return out
