from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from core.access import is_coach_in, note_teams, teams_of
from core.models import User
from push import notify

from .models import Badge, BadgeAward
from .serializers import BadgeSerializer, BadgeWriteSerializer


def require_coach(user, team):
    if not is_coach_in(user, team):
        raise PermissionDenied(gettext("Only coaches can change the badges of a team"))


def badges_of(queryset):
    return queryset.prefetch_related("awards")


class TeamBadgesView(APIView):
    @extend_schema(responses=BadgeSerializer(many=True))
    def get(self, request, team_id):
        """The badges of a team, with who has them. Every member reads them."""
        team = get_object_or_404(teams_of(request.user), pk=team_id)
        return Response(BadgeSerializer(badges_of(team.badges.all()), many=True).data)

    @extend_schema(request=BadgeWriteSerializer, responses={201: BadgeSerializer})
    def post(self, request, team_id):
        team = get_object_or_404(teams_of(request.user), pk=team_id)
        require_coach(request.user, team)
        data = BadgeWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        badge = Badge.objects.create(team=team, created_by=request.user, **data.validated_data)
        return Response(BadgeSerializer(badge).data, status=status.HTTP_201_CREATED)


def coached_badge(request, pk):
    """404 for a badge of a team the user is not in, 403 for one of a team they are in without coaching it."""
    badge = get_object_or_404(Badge.objects.filter(team__in=teams_of(request.user)).select_related("team"), pk=pk)
    require_coach(request.user, badge.team)
    return badge


class BadgeDetailView(APIView):
    @extend_schema(request=BadgeWriteSerializer, responses=BadgeSerializer)
    def put(self, request, pk):
        """Change name, description, icon or colour. Archers who have it keep it and show the new look."""
        badge = coached_badge(request, pk)
        data = BadgeWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        for field, value in data.validated_data.items():
            setattr(badge, field, value)
        badge.save()
        return Response(BadgeSerializer(badges_of(Badge.objects.filter(pk=badge.pk)).get()).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        """Deletes the badge and takes it back from everyone who has it."""
        coached_badge(request, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AwardView(APIView):
    @staticmethod
    def _badge_and_archer(request, pk, user_id):
        """A coach of the badge's team may award it to an archer who shoots in that team (`note_teams`, as coach notes)."""
        badge = coached_badge(request, pk)
        archer = User.objects.filter(pk=user_id).first()
        if archer is None or not note_teams(request.user, archer).filter(pk=badge.team_id).exists():
            raise PermissionDenied(gettext("Only the archer's coaches in this team can award this badge"))
        return badge, archer

    @extend_schema(request=None, responses={200: BadgeSerializer, 201: BadgeSerializer})
    def put(self, request, pk, user_id):
        """Award the badge. Safe to repeat: an archer who has it keeps the first award. The archer gets a push."""
        badge, archer = self._badge_and_archer(request, pk, user_id)
        created = False
        try:
            with transaction.atomic():
                _, created = BadgeAward.objects.get_or_create(badge=badge, archer=archer, defaults={"awarded_by": request.user})
        except IntegrityError:  # awarded by someone else at the same moment
            pass
        if created:
            notify.badge_awarded(badge, archer)
        return Response(
            BadgeSerializer(badges_of(Badge.objects.filter(pk=badge.pk)).get()).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @extend_schema(responses={204: None})
    def delete(self, request, pk, user_id):
        """Take the badge back. Safe to repeat."""
        badge, archer = self._badge_and_archer(request, pk, user_id)
        BadgeAward.objects.filter(badge=badge, archer=archer).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AwardableView(APIView):
    @extend_schema(responses=BadgeSerializer(many=True))
    def get(self, request, user_id):
        """The badges you may award to this archer, with who has them: those of the teams you coach them in."""
        archer = User.objects.filter(pk=user_id).first()
        if archer is None:
            return Response([])
        return Response(BadgeSerializer(badges_of(Badge.objects.filter(team__in=note_teams(request.user, archer))), many=True).data)
