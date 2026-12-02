import django_filters
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.access import is_coach_in, teams_of
from core.models import COACH_ROLES, Role, TeamMember, Tombstone
from core.tombstones import forget

from push import notify

from .defaults import localize, localize_name, starters
from .models import Evaluation, Template, TemplateVersion
from .serializers import EvaluationSerializer, FormStarterSerializer, TemplateSerializer, TemplateWriteSerializer, clean_criteria


def team_of(request, team_id):
    """404 for teams the user is not in, so team ids can't be probed."""
    return get_object_or_404(teams_of(request.user), pk=team_id)


def require_coach(user, team):
    if not is_coach_in(user, team):
        raise PermissionDenied(gettext("Only coaches can change the forms of a team"))


class StarterListView(APIView):
    @extend_schema(responses=FormStarterSerializer(many=True))
    def get(self, request):
        """The forms that ship with Fletchr, in the language of the request. A coach starts a new form from one; nothing is
        saved until they save it as the team's own. The criteria come with their keys, so the team's copy reads in the
        language of each member as long as a text is unchanged."""
        return Response(starters())


class TemplateListView(APIView):
    @extend_schema(responses=TemplateSerializer(many=True))
    def get(self, request, team_id):
        """The forms of a team, newest version of each. Every member can read them (an archer fills in a self-assessment).
        A new team has none: a coach makes one, empty or from a form that ships with Fletchr."""
        team = team_of(request, team_id)
        return Response(TemplateSerializer(team.evaluation_templates.prefetch_related("versions"), many=True).data)

    @extend_schema(request=TemplateWriteSerializer, responses={201: TemplateSerializer})
    def post(self, request, team_id):
        team = team_of(request, team_id)
        require_coach(request.user, team)
        serializer = TemplateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if "name" not in data or "criteria" not in data:
            return Response({"detail": gettext("A form needs a name and criteria")}, status=status.HTTP_400_BAD_REQUEST)
        template = Template.objects.create(team=team, name=data["name"])
        TemplateVersion.objects.create(
            template=template, number=1, name=template.name, scale=data.get("scale", 5), criteria=clean_criteria(data["criteria"], template), created_by=request.user
        )
        return Response(TemplateSerializer(template).data, status=status.HTTP_201_CREATED)


class TemplateDetailView(APIView):
    @staticmethod
    def _template(request, pk):
        return get_object_or_404(Template.objects.filter(team__in=teams_of(request.user)).select_related("team"), pk=pk)

    @extend_schema(responses=TemplateSerializer)
    def get(self, request, pk):
        return Response(TemplateSerializer(self._template(request, pk)).data)

    @extend_schema(request=TemplateWriteSerializer, responses=TemplateSerializer)
    def put(self, request, pk):
        """Change the name or the criteria. A change makes a new version; evaluations made before keep the one they were made with."""
        template = self._template(request, pk)
        require_coach(request.user, template.team)
        serializer = TemplateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        latest = template.latest
        criteria = clean_criteria(data["criteria"], template) if "criteria" in data else latest.criteria
        name = data.get("name", template.name)
        # What the app sends back is the form in the language it was shown in: the same text in another language is no change.
        if localize(criteria) != localize(latest.criteria) or localize_name(name) != localize_name(template.name):
            template.name = name
            template.save(update_fields=["name"])
            TemplateVersion.objects.create(template=template, number=latest.number + 1, name=name, scale=latest.scale, criteria=criteria, created_by=request.user)
        return Response(TemplateSerializer(template).data)

    @extend_schema(responses={204: None, 409: None})
    def delete(self, request, pk):
        """Only a form without evaluations: the others are kept, so that what was rated stays readable."""
        template = self._template(request, pk)
        require_coach(request.user, template.team)
        if Evaluation.objects.filter(template_version__template=template).exists():
            return Response({"detail": gettext("Evaluations were made with this form, so it stays")}, status=status.HTTP_409_CONFLICT)
        template.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class EvaluationPermission(BasePermission):
    """Everyone who can see an evaluation can read it; the author changes it; the author or a team admin deletes it."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if obj.author_id == request.user.id:
            return True
        return request.method == "DELETE" and obj.team_id in view.admin_team_ids(request.user)


def readers_with_a_copy(evaluation):
    """Whose phone may keep this evaluation: its author, and the archer if they can read it (shared by the coach, or their own).
    The other coaches of the team read evaluations online only."""
    readers = [evaluation.author_id] if evaluation.author_id else []
    if evaluation.kind == Evaluation.Kind.SELF or evaluation.visibility == Evaluation.Visibility.SHARED:
        readers.append(evaluation.archer_id)
    return readers


def forget_withdrawn(evaluation, was_shared):
    """An evaluation that was shared with the archer and no longer is: their phone drops it, as if it were deleted."""
    if was_shared and evaluation.visibility != Evaluation.Visibility.SHARED:
        forget(Tombstone.Kind.EVALUATION, evaluation.uid, [evaluation.archer_id])


class EvaluationFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="date", lookup_expr="lte")
    updated_after = django_filters.IsoDateTimeFilter(field_name="updated_at", lookup_expr="gt", help_text="Changed after this time")
    template = django_filters.NumberFilter(field_name="template_version__template", help_text="Made with this form, in any version")

    class Meta:
        model = Evaluation
        fields = ["archer", "team", "kind", "author", "date_from", "date_to", "template"]


class EvaluationViewSet(viewsets.ModelViewSet):
    serializer_class = EvaluationSerializer
    permission_classes = [IsAuthenticated, EvaluationPermission]
    filterset_class = EvaluationFilter
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    @staticmethod
    def admin_team_ids(user):
        return set(TeamMember.objects.filter(user=user, role=Role.ADMIN).values_list("team_id", flat=True))

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request is not None and self.request.user.is_authenticated:
            context["admin_team_ids"] = self.admin_team_ids(self.request.user)
        return context

    @staticmethod
    def visible_to(user):
        coached = TeamMember.objects.filter(user=user, role__in=COACH_ROLES).values("team")
        # A coach sees every evaluation of their teams (the archers' own too). An archer sees what a coach shared and what they wrote.
        return Evaluation.objects.filter(
            Q(team__in=coached)
            | Q(archer=user, kind=Evaluation.Kind.COACH, visibility=Evaluation.Visibility.SHARED)
            | Q(archer=user, kind=Evaluation.Kind.SELF)
            | Q(author=user)
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Evaluation.objects.none()
        return self.visible_to(self.request.user).select_related("author__profile", "archer__profile", "template_version").prefetch_related("scores")

    def perform_create(self, serializer):
        evaluation = serializer.save(author=self.request.user)
        notify.evaluation_saved(evaluation, was_shared=False)

    def perform_update(self, serializer):
        was_shared = notify.evaluation_shared(serializer.instance)
        evaluation = serializer.save()
        forget_withdrawn(evaluation, was_shared)
        notify.evaluation_saved(evaluation, was_shared)

    def perform_destroy(self, instance):
        with transaction.atomic():
            forget(Tombstone.Kind.EVALUATION, instance.uid, readers_with_a_copy(instance))
            instance.delete()


@extend_schema(tags=["evaluations"], request=EvaluationSerializer, responses={200: EvaluationSerializer, 201: EvaluationSerializer, 410: None})
class EvaluationPutView(APIView):
    """Write an evaluation by the uid the app gave it, or change it. Safe to repeat: the same request again changes nothing and sends no second push.

    Only the author can write it; one of somebody else is answered like one that does not exist. An evaluation that was
    deleted gives 410. The same rules as for `POST`, and the scores are replaced as a whole. A photo or clip the server
    has not seen yet is a 400 on that field.
    """

    permission_classes = [IsAuthenticated]

    def put(self, request, uid):
        user = request.user
        evaluation = Evaluation.objects.filter(uid=uid).select_related("author__profile", "archer__profile", "template_version").first()
        if evaluation is None and Tombstone.objects.filter(kind=Tombstone.Kind.EVALUATION, uid=uid, owner=user).exists():
            return Response({"detail": gettext("This evaluation was deleted")}, status=status.HTTP_410_GONE)
        if evaluation is not None and (evaluation.author_id != user.id or not EvaluationViewSet.visible_to(user).filter(pk=evaluation.pk).exists()):
            raise NotFound
        context = {"request": request, "admin_team_ids": EvaluationViewSet.admin_team_ids(user)}
        serializer = EvaluationSerializer(evaluation, data=request.data, context=context)
        serializer.is_valid(raise_exception=True)
        was_shared = evaluation is not None and notify.evaluation_shared(evaluation)
        saved = serializer.save(author=user, uid=uid) if evaluation is None else serializer.save()
        forget_withdrawn(saved, was_shared)
        notify.evaluation_saved(saved, was_shared)
        return Response(EvaluationSerializer(saved, context=context).data, status=200 if evaluation else 201)
