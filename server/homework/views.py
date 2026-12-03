from datetime import timedelta

from django.db import transaction
from django.db.models import F, Max, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from core.access import note_teams
from core.models import COACH_ROLES, TeamMember, Tombstone, User
from core.tombstones import forget
from push import notify

from .models import Homework, HomeworkTick
from .serializers import HomeworkChangeSerializer, HomeworkGiveSerializer, HomeworkSerializer, HomeworkTickWriteSerializer, check_dates

# Homework done or ended longer ago is not kept on the phone: the first pull of an app run drops what this list leaves out.
KEEP_DAYS = 90


class Gone(APIException):
    status_code = status.HTTP_410_GONE
    default_detail = "gone"


def readable(user):
    """Homework `user` may read: their own, and that of the members of the teams they coach."""
    coached = TeamMember.objects.filter(user=user, role__in=COACH_ROLES).values("team")
    return Homework.objects.filter(Q(archer=user) | Q(team__in=coached, archer__memberships__team=F("team"))).distinct()


def may_write(user, homework):
    """A coach of the homework's team, while the archer still shoots in it (the same rule as coach notes and checklists)."""
    return note_teams(user, homework.archer).filter(pk=homework.team_id).exists()


def may_tick(user, homework):
    """The archer, and for an archer without an account the coach."""
    return homework.archer_id == user.pk or (homework.archer.is_managed and may_write(user, homework))


def with_ticks(queryset):
    return queryset.select_related("archer__profile", "created_by__profile").prefetch_related("ticks")


def withdrawn(user, uids):
    return set(Tombstone.objects.filter(kind=Tombstone.Kind.HOMEWORK, uid__in=uids, owner=user).values_list("uid", flat=True))


def one(request, uid):
    homework = with_ticks(readable(request.user)).filter(uid=uid).first()
    if homework is None:
        if withdrawn(request.user, [uid]):
            raise Gone(gettext("This homework was withdrawn"))
        raise NotFound
    return homework


def writable_rows(request, rows):
    """Those of `rows` the user may change. 404 when they see none of them, 403 when they may change none."""
    if not rows:
        raise NotFound
    mine = [h for h in rows if may_write(request.user, h)]
    if not mine:
        raise PermissionDenied(gettext("Only the archer's coaches can change this homework"))
    return mine


def change(request, rows):
    data = HomeworkChangeSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    with transaction.atomic():
        for homework in rows:
            check_dates(homework.starts_on, data.validated_data["due_on"], homework.per_week)
            for name, value in data.validated_data.items():
                setattr(homework, name, value.strip() if isinstance(value, str) else value)
            homework.save()


def withdraw(request, rows):
    """Everyone who may have a copy on the phone (the archer and the team's coaches) is told it is gone."""
    with transaction.atomic():
        for homework in rows:
            coaches = TeamMember.objects.filter(team_id=homework.team_id, role__in=COACH_ROLES).values_list("user_id", flat=True)
            forget(Tombstone.Kind.HOMEWORK, homework.uid, [homework.archer_id, request.user.pk, *coaches])
            homework.delete()


def answer(request, uid):
    """The homework as it is now, read again so the tick just written is in it."""
    return Response(HomeworkSerializer(with_ticks(Homework.objects.filter(uid=uid)).get()).data)


class HomeworkListView(APIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("archer", OpenApiTypes.INT, description="All homework of this archer, however old"),
            OpenApiParameter("updated_after", OpenApiTypes.DATETIME, description="Homework changed after this time (the copy on the phone)"),
        ],
        responses=HomeworkSerializer(many=True),
    )
    def get(self, request):
        """The homework the user may read, newest first. Without `archer` what was done or ended more than 90 days ago is left out."""
        rows = readable(request.user)
        archer = request.query_params.get("archer")
        if archer is not None:
            if not archer.isdigit():
                raise serializers.ValidationError({"archer": gettext("Give a number")})
            rows = rows.filter(archer_id=int(archer))
        else:
            limit = timezone.localdate() - timedelta(days=KEEP_DAYS)
            old = Homework.objects.annotate(last=Max("ticks__day")).filter(Q(per_week=None, last__lt=limit) | Q(per_week__isnull=False, due_on__lt=limit))
            rows = rows.exclude(pk__in=old.values("pk"))
        after = request.query_params.get("updated_after")
        if after is not None:
            at = parse_datetime(after)
            if at is None:
                raise serializers.ValidationError({"updated_after": gettext("Give a date and time")})
            rows = rows.filter(updated_at__gt=at)
        return Response(HomeworkSerializer(with_ticks(rows), many=True).data)


class HomeworkGroupView(APIView):
    @extend_schema(request=HomeworkGiveSerializer, responses=HomeworkSerializer(many=True))
    def put(self, request, group):
        """Give homework to archers of a team, under the ids the app made. Safe to repeat: rows that exist stay as they are,
        withdrawn ones are not made again. Archers the user does not coach (any more) are left out."""
        data = HomeworkGiveSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        fields = dict(data.validated_data)
        team, asked = fields.pop("team"), fields.pop("archers")
        fields["description"] = fields["description"].strip()
        uids = [a["uid"] for a in asked]
        if Homework.objects.filter(Q(group=group) | Q(uid__in=uids)).exclude(group=group, team=team).exists():
            raise NotFound
        skip = withdrawn(request.user, uids) | set(Homework.objects.filter(uid__in=uids).values_list("uid", flat=True))
        archers = User.objects.in_bulk([a["archer"] for a in asked if a["uid"] not in skip])
        made = []
        with transaction.atomic():
            for a in asked:
                archer = archers.get(a["archer"]) if a["uid"] not in skip else None
                if archer is not None and note_teams(request.user, archer).filter(pk=team.pk).exists():
                    made.append(Homework.objects.create(uid=a["uid"], group=group, team=team, archer=archer, created_by=request.user, **fields))
            notify.homework_given(made, request.user)
        rows = with_ticks(readable(request.user)).filter(group=group)
        if not rows:
            if skip:
                raise Gone(gettext("This homework was withdrawn"))
            raise PermissionDenied(gettext("Only the archer's coaches can give homework"))
        return Response(HomeworkSerializer(rows, many=True).data)

    @extend_schema(request=HomeworkChangeSerializer, responses=HomeworkSerializer(many=True))
    def patch(self, request, group):
        """Change it for every archer of the group."""
        rows = with_ticks(readable(request.user)).filter(group=group)
        change(request, writable_rows(request, rows))
        return Response(HomeworkSerializer(rows.all(), many=True).data)

    @extend_schema(responses={204: None})
    def delete(self, request, group):
        """Withdraw it from every archer of the group, with the ticks."""
        withdraw(request, writable_rows(request, with_ticks(readable(request.user)).filter(group=group)))
        return Response(status=status.HTTP_204_NO_CONTENT)


class HomeworkDetailView(APIView):
    @extend_schema(responses=HomeworkSerializer)
    def get(self, request, uid):
        return Response(HomeworkSerializer(one(request, uid)).data)

    @extend_schema(request=HomeworkChangeSerializer, responses=HomeworkSerializer)
    def patch(self, request, uid):
        """Change it for this archer only."""
        change(request, writable_rows(request, [one(request, uid)]))
        return answer(request, uid)

    @extend_schema(responses={204: None})
    def delete(self, request, uid):
        """Withdraw it from this archer only, with the ticks."""
        withdraw(request, writable_rows(request, [one(request, uid)]))
        return Response(status=status.HTTP_204_NO_CONTENT)


class HomeworkTickView(APIView):
    @staticmethod
    def _homework(request, uid):
        homework = one(request, uid)
        if not may_tick(request.user, homework):
            raise PermissionDenied(gettext("Only the archer can tick off their homework"))
        return homework

    @extend_schema(request=HomeworkTickWriteSerializer, responses=HomeworkSerializer)
    def put(self, request, uid, day):
        """Done on this day (a date on the phone). Safe to repeat; homework to do once keeps only the last day sent."""
        homework = self._homework(request, uid)
        data = HomeworkTickWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        latest = timezone.localdate() + timedelta(days=1)  # the phone may be a time zone ahead
        if homework.per_week is not None:
            latest = min(latest, homework.due_on)
        if not homework.starts_on <= day <= latest:
            raise serializers.ValidationError({"day": gettext("This day is outside the time of the homework")})
        with transaction.atomic():
            if homework.per_week is None:
                homework.ticks.exclude(day=day).delete()
            HomeworkTick.objects.update_or_create(
                homework=homework, day=day, defaults={"comment": data.validated_data["comment"].strip(), "ticked_by": request.user}
            )
            homework.save(update_fields=["updated_at"])
        return answer(request, uid)

    @extend_schema(responses=HomeworkSerializer)
    def delete(self, request, uid, day):
        """Take the tick of this day back. Safe to repeat."""
        homework = self._homework(request, uid)
        with transaction.atomic():
            HomeworkTick.objects.filter(homework=homework, day=day).delete()
            homework.save(update_fields=["updated_at"])
        return answer(request, uid)
