from django.utils.translation import gettext
from rest_framework import serializers

from core.models import Team, display_name

from .models import Homework, HomeworkTick

MAX_ARCHERS = 200


class HomeworkTickSerializer(serializers.ModelSerializer):
    class Meta:
        model = HomeworkTick
        fields = ["day", "comment", "ticked_by", "ticked_at"]


class HomeworkSerializer(serializers.ModelSerializer):
    """Homework with its ticks. Whether it is open, done or overdue is worked out by the app, from the day on the phone."""

    ticks = HomeworkTickSerializer(many=True, read_only=True)
    archer_name = serializers.SerializerMethodField()
    archer_managed = serializers.BooleanField(source="archer.is_managed", read_only=True, help_text="The archer has no account, so the coach ticks")
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Homework
        fields = [
            "uid", "group", "team", "archer", "archer_name", "archer_managed", "title", "description", "link", "starts_on", "due_on", "per_week",
            "created_by", "created_by_name", "created_at", "updated_at", "ticks",
        ]

    def get_archer_name(self, homework) -> str:
        return display_name(homework.archer)

    def get_created_by_name(self, homework) -> str:
        return display_name(homework.created_by) if homework.created_by else ""


class HomeworkChangeSerializer(serializers.Serializer):
    """What can be changed afterwards. `per_week` cannot: the ticks so far would mean something else."""

    title = serializers.CharField(max_length=150)
    description = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")
    link = serializers.URLField(max_length=500, required=False, allow_blank=True, default="")
    due_on = serializers.DateField(required=False, allow_null=True, default=None)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(gettext("Homework needs a title"))
        return value

    def validate_link(self, value):
        if value and not value.lower().startswith("https://"):
            raise serializers.ValidationError(gettext("A link starts with https://"))
        return value


def check_dates(starts_on, due_on, per_week):
    if due_on is None and per_week is not None:
        raise serializers.ValidationError({"due_on": gettext("Repeating homework needs a last day")})
    if due_on is not None and due_on < starts_on:
        raise serializers.ValidationError({"due_on": gettext("The last day is before the first")})


class HomeworkArcherSerializer(serializers.Serializer):
    uid = serializers.UUIDField(help_text="Made by the app, the id of this archer's homework")
    archer = serializers.IntegerField()


class HomeworkGiveSerializer(HomeworkChangeSerializer):
    team = serializers.PrimaryKeyRelatedField(queryset=Team.objects.all())
    archers = HomeworkArcherSerializer(many=True, allow_empty=False)
    starts_on = serializers.DateField()
    per_week = serializers.IntegerField(min_value=1, max_value=7, required=False, allow_null=True, default=None)

    def validate_archers(self, value):
        if len(value) > MAX_ARCHERS or len({a["uid"] for a in value}) != len(value) or len({a["archer"] for a in value}) != len(value):
            raise serializers.ValidationError(gettext("Choose each archer once"))
        return value

    def validate(self, attrs):
        check_dates(attrs["starts_on"], attrs["due_on"], attrs["per_week"])
        return attrs


class HomeworkTickWriteSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
