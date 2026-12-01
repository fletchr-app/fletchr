from django.utils.translation import gettext
from rest_framework import serializers

from core.models import display_name

from . import catalogue
from .models import Badge, BadgeAward


class BadgeSerializer(serializers.ModelSerializer):
    holders = serializers.SerializerMethodField(help_text="The archers who have it")

    class Meta:
        model = Badge
        fields = ["id", "team", "name", "description", "icon", "color", "holders", "created_at"]

    def get_holders(self, badge) -> list[int]:
        return [a.archer_id for a in badge.awards.all()]


class BadgeWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60)
    description = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
    icon = serializers.CharField(max_length=40)
    color = serializers.CharField(max_length=20)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("A badge needs a name"))
        return value

    def validate_description(self, value):
        return value.strip()

    def validate_icon(self, value):
        if value not in catalogue.icons():
            raise serializers.ValidationError(gettext("Choose one of the icons"))
        return value

    def validate_color(self, value):
        if value not in catalogue.colors():
            raise serializers.ValidationError(gettext("Choose one of the colours"))
        return value


class HeldBadgeSerializer(serializers.Serializer):
    """A badge as it shows next to an archer: on the profile, in the roster."""

    id = serializers.IntegerField(help_text="The badge")
    name = serializers.CharField()
    description = serializers.CharField()
    icon = serializers.CharField()
    color = serializers.CharField()
    team_name = serializers.CharField()
    awarded_at = serializers.DateTimeField()
    awarded_by_name = serializers.CharField()


def _held(award):
    badge = award.badge
    return {
        "id": badge.pk,
        "name": badge.name,
        "description": badge.description,
        "icon": badge.icon,
        "color": badge.color,
        "team_name": badge.team.name,
        "awarded_at": award.awarded_at,
        "awarded_by_name": display_name(award.awarded_by) if award.awarded_by else "",
    }


def held_by(user_ids):
    """The badges of each of these people, oldest award first, read in one query: {user id: [badge, ...]}."""
    out = {}
    rows = BadgeAward.objects.filter(archer_id__in=list(user_ids)).select_related("badge__team", "awarded_by__profile")
    for award in rows:
        out.setdefault(award.archer_id, []).append(HeldBadgeSerializer(_held(award)).data)
    return out
