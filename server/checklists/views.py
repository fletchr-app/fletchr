from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from core.access import is_coach_in, note_teams, teams_of
from core.models import COACH_ROLES, Profile, TeamMember, Tombstone, User
from core.tombstones import forget

from .models import Checklist, ChecklistEntry, ChecklistNote, ChecklistTemplate
from .serializers import (
    ChecklistAssignSerializer,
    ChecklistSerializer,
    ChecklistEntryWriteSerializer,
    ChecklistFinishSerializer,
    ChecklistNoteWriteSerializer,
    ChecklistStarterSerializer,
    ChecklistTemplateSerializer,
    ChecklistTemplateWriteSerializer,
    clean_sections,
    items_of,
)
from .starters import starters


def badge_of(team, badge_id):
    """The badge a template offers: one of its own team, or none."""
    if badge_id is None:
        return None
    badge = team.badges.filter(pk=badge_id).first()
    if badge is None:
        raise serializers.ValidationError({"badge": gettext("Choose a badge of this team")})
    return badge


def team_of(request, team_id):
    """404 for teams the user is not in, so team ids can't be probed."""
    return get_object_or_404(teams_of(request.user), pk=team_id)


def require_coach(user, team):
    if not is_coach_in(user, team):
        raise PermissionDenied(gettext("Only coaches can change the checklists of a team"))


def readable(user):
    """Lists `user` may read: their own, and those of the members of the teams they coach."""
    coached = TeamMember.objects.filter(user=user, role__in=COACH_ROLES).values("team")
    return Checklist.objects.filter(Q(archer=user) | Q(team__in=coached, archer__memberships__team=F("team"))).distinct()


def may_write(user, checklist):
    """A coach of the list's team, while the archer still shoots in it (`note_teams`, the same rule as coach notes)."""
    return note_teams(user, checklist.archer).filter(pk=checklist.team_id).exists()


def with_answers(queryset):
    return queryset.select_related("archer__profile", "assigned_by__profile").prefetch_related("entries__ticked_by__profile", "notes__updated_by__profile")


class Gone(APIException):
    status_code = status.HTTP_410_GONE
    default_detail = "gone"


def raise_if_deleted(user, uid):
    """A write that waited on the phone for a list deleted meanwhile is told so (410), so the phone shows it as failed."""
    if Tombstone.objects.filter(kind=Tombstone.Kind.CHECKLIST, uid=uid, owner=user).exists():
        raise Gone(gettext("This checklist was deleted"))


def writable_list(request, uid):
    checklist = with_answers(readable(request.user)).filter(uid=uid).first()
    if checklist is None:
        raise_if_deleted(request.user, uid)
        raise NotFound
    if not may_write(request.user, checklist):
        raise PermissionDenied(gettext("Only the archer's coaches can change this checklist"))
    return checklist


def answer(checklist):
    """The list as it is now, read again so the answers just written are in it."""
    return Response(ChecklistSerializer(with_answers(Checklist.objects.filter(pk=checklist.pk)).get()).data)


class TemplateListView(APIView):
    @extend_schema(responses=ChecklistTemplateSerializer(many=True))
    def get(self, request, team_id):
        """The checklists of a team that coaches assign. Coaches only: archers read the lists assigned to them."""
        team = team_of(request, team_id)
        require_coach(request.user, team)
        return Response(ChecklistTemplateSerializer(team.checklist_templates.all(), many=True).data)

    @extend_schema(request=ChecklistTemplateWriteSerializer, responses={201: ChecklistTemplateSerializer})
    def post(self, request, team_id):
        team = team_of(request, team_id)
        require_coach(request.user, team)
        data = ChecklistTemplateWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        sections, used = clean_sections(data.validated_data["sections"])
        template = ChecklistTemplate.objects.create(
            team=team, name=data.validated_data["name"], description=data.validated_data["description"].strip(), sections=sections, used_keys=used,
            badge=badge_of(team, data.validated_data.get("badge")), created_by=request.user,
        )
        return Response(ChecklistTemplateSerializer(template).data, status=status.HTTP_201_CREATED)


class StarterListView(APIView):
    @extend_schema(responses=ChecklistStarterSerializer(many=True))
    def get(self, request):
        """The checklists that ship with Fletchr, in the language of the request. A coach starts a new checklist from one;
        nothing is saved until they save it as the team's own."""
        return Response(starters())


class CoachedTemplatesView(APIView):
    @extend_schema(responses=ChecklistTemplateSerializer(many=True))
    def get(self, request):
        """The checklists of all teams the user coaches, for the copy on the phone (assigning without a connection)."""
        coached = TeamMember.objects.filter(user=request.user, role__in=COACH_ROLES).values("team")
        return Response(ChecklistTemplateSerializer(ChecklistTemplate.objects.filter(team__in=coached), many=True).data)


class TemplateDetailView(APIView):
    @staticmethod
    def _template(request, pk):
        template = get_object_or_404(ChecklistTemplate.objects.filter(team__in=teams_of(request.user)).select_related("team"), pk=pk)
        require_coach(request.user, template.team)
        return template

    @extend_schema(responses=ChecklistTemplateSerializer)
    def get(self, request, pk):
        return Response(ChecklistTemplateSerializer(self._template(request, pk)).data)

    @extend_schema(request=ChecklistTemplateWriteSerializer, responses=ChecklistTemplateSerializer)
    def put(self, request, pk):
        """Change the template. Lists assigned before keep the sections they were assigned with."""
        template = self._template(request, pk)
        data = ChecklistTemplateWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        template.sections, template.used_keys = clean_sections(data.validated_data["sections"], template.used_keys)
        template.name = data.validated_data["name"]
        template.description = data.validated_data["description"].strip()
        if "badge" in data.validated_data:  # an app from before badges leaves it out
            template.badge = badge_of(template.team, data.validated_data["badge"])
        template.save()
        return Response(ChecklistTemplateSerializer(template).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        """Lists assigned from it stay, with their answers."""
        self._template(request, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ChecklistListView(APIView):
    @extend_schema(
        parameters=[
            OpenApiParameter("archer", OpenApiTypes.INT, description="Lists of this archer"),
            OpenApiParameter("template", OpenApiTypes.INT, description="Lists assigned from this template (the team grid)"),
            OpenApiParameter("updated_after", OpenApiTypes.DATETIME, description="Lists changed after this time (the copy on the phone)"),
        ],
        responses=ChecklistSerializer(many=True),
    )
    def get(self, request):
        """The lists the user may read, newest first: their own, and those of the archers they coach."""
        lists = readable(request.user)
        for name in ("archer", "template"):
            value = request.query_params.get(name)
            if value is not None:
                if not value.isdigit():
                    raise serializers.ValidationError({name: gettext("Give a number")})
                lists = lists.filter(**{f"{name}_id": int(value)})
        after = request.query_params.get("updated_after")
        if after is not None:
            at = parse_datetime(after)
            if at is None:
                raise serializers.ValidationError({"updated_after": gettext("Give a date and time")})
            lists = lists.filter(updated_at__gt=at)
        return Response(ChecklistSerializer(with_answers(lists), many=True).data)


class ChecklistDetailView(APIView):
    @extend_schema(responses=ChecklistSerializer)
    def get(self, request, uid):
        checklist = with_answers(readable(request.user)).filter(uid=uid).first()
        if checklist is None:
            raise NotFound
        return Response(ChecklistSerializer(checklist).data)

    @extend_schema(request=ChecklistAssignSerializer, responses={200: ChecklistSerializer, 201: ChecklistSerializer})
    def put(self, request, uid):
        """Assign a template to an archer, under the uid the app made. Safe to repeat: a list that exists is answered as it is."""
        existing = readable(request.user).filter(uid=uid).first()
        if existing is not None:
            return answer(existing)
        if Checklist.objects.filter(uid=uid).exists():
            raise NotFound
        raise_if_deleted(request.user, uid)
        data = ChecklistAssignSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        template = data.validated_data["template"]
        archer = User.objects.filter(pk=data.validated_data["archer"]).first()
        if archer is None or not note_teams(request.user, archer).filter(pk=template.team_id).exists():
            raise PermissionDenied(gettext("Only the archer's coaches can assign a checklist"))
        checklist = Checklist.objects.create(
            uid=uid, team_id=template.team_id, archer=archer, template=template, name=template.name, description=template.description,
            sections=template.sections, assigned_by=request.user,
        )
        response = answer(checklist)
        response.status_code = status.HTTP_201_CREATED
        return response

    @extend_schema(request=ChecklistFinishSerializer, responses=ChecklistSerializer)
    def patch(self, request, uid):
        """Mark the list finished, or open again."""
        checklist = writable_list(request, uid)
        data = ChecklistFinishSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        checklist.finished_at = (checklist.finished_at or timezone.now()) if data.validated_data["finished"] else None
        checklist.save(update_fields=["finished_at", "updated_at"])
        return answer(checklist)

    @extend_schema(responses={204: None})
    def delete(self, request, uid):
        """Everyone who may have a copy on the phone (the archer and the team's coaches) is told it is gone."""
        checklist = writable_list(request, uid)
        coaches = TeamMember.objects.filter(team_id=checklist.team_id, role__in=COACH_ROLES).values_list("user_id", flat=True)
        with transaction.atomic():
            checklist.delete()
            forget(Tombstone.Kind.CHECKLIST, checklist.uid, [checklist.archer_id, request.user.id, *coaches])
        return Response(status=status.HTTP_204_NO_CONTENT)


class EntryView(APIView):
    @extend_schema(request=ChecklistEntryWriteSerializer, responses=ChecklistSerializer)
    def put(self, request, uid, item):
        """Tick an item or give its answer; not done and no value takes the answer back. An item that is a field of the
        profile writes the profile. Safe to repeat."""
        checklist = writable_list(request, uid)
        spec = items_of(checklist.sections).get(item)
        if spec is None:
            raise NotFound
        data = ChecklistEntryWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        done, value = data.validated_data["done"], data.validated_data["value"].strip()
        if spec["kind"] == "tick":
            value = ""
        elif value:
            if spec["kind"] == "choice" and value not in spec["options"]:
                raise serializers.ValidationError({"value": gettext("Choose one of the options")})
            done = True
        ticked_at = min(data.validated_data.get("ticked_at") or timezone.now(), timezone.now())
        with transaction.atomic():
            if "field" in spec:
                Profile.objects.filter(user=checklist.archer).update(**{spec["field"]: value})
            if done or value:
                ChecklistEntry.objects.update_or_create(
                    checklist=checklist, item=item, defaults={"done": done, "value": value, "ticked_by": request.user, "ticked_at": ticked_at}
                )
            else:
                ChecklistEntry.objects.filter(checklist=checklist, item=item).delete()
            checklist.save(update_fields=["updated_at"])
        return answer(checklist)


class NoteView(APIView):
    @extend_schema(request=ChecklistNoteWriteSerializer, responses=ChecklistSerializer)
    def put(self, request, uid, section):
        """The remarks and what to work on of a section. Empty texts remove them."""
        checklist = writable_list(request, uid)
        if section not in {s["key"] for s in checklist.sections}:
            raise NotFound
        data = ChecklistNoteWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        remarks, work_on = data.validated_data["remarks"].strip(), data.validated_data["work_on"].strip()
        with transaction.atomic():
            if remarks or work_on:
                ChecklistNote.objects.update_or_create(
                    checklist=checklist, section=section, defaults={"remarks": remarks, "work_on": work_on, "updated_by": request.user}
                )
            else:
                ChecklistNote.objects.filter(checklist=checklist, section=section).delete()
            checklist.save(update_fields=["updated_at"])
        return answer(checklist)
