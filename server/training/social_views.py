"""Routes for thumbs up and comments. Who may do what is in `social.py`."""
from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from django.utils.translation import gettext

from core.access import can_see_avatar, relations_of
from core.serializers import avatar_url
from push import notify

from .merge import resolve_session_id
from .models import Comment, Thumb
from .serializers import CommentSerializer, OwnSocialSerializer, ThumbListSerializer, ThumbStateSerializer
from .social import active_own_sessions, author_name, can_delete, comments_for, reactable_sessions, readable_sessions, shows_name, social_for, thumbs_for


def readable_session(request, session_id, react=False):
    """A session the viewer may see, or 404. A merged id gives the session it went into. With `react`: one the viewer may
    also give a thumbs up on and comment; a stranger reading a public session gets 403 (strangers only read)."""
    pk = resolve_session_id(session_id) or session_id
    session = readable_sessions(request.user).filter(pk=pk).first()
    if session is None:
        raise NotFound()
    if react and not reactable_sessions(request.user).filter(pk=pk).exists():
        raise PermissionDenied(gettext("Only the archer's team and friends can react to this session"))
    return session


def thumb_state(session, viewer):
    return {"thumbs": thumbs_for(viewer).filter(session=session).count(), "mine": Thumb.objects.filter(session=session, user=viewer).exists()}


class ThumbView(APIView):
    """Your thumbs up for a session: PUT gives it, DELETE takes it back. Both may be repeated."""

    @extend_schema(request=None, responses=ThumbStateSerializer)
    def put(self, request, session_id):
        session = readable_session(request, session_id, react=True)
        try:
            with transaction.atomic():
                Thumb.objects.create(session=session, user=request.user)
        except IntegrityError:
            pass  # already given: nothing changes and nobody is told again
        else:
            notify.thumb_given(session, request.user)
        return Response(thumb_state(session, request.user))

    @extend_schema(responses=ThumbStateSerializer)
    def delete(self, request, session_id):
        session = readable_session(request, session_id)
        Thumb.objects.filter(session=session, user=request.user).delete()
        return Response(thumb_state(session, request.user))


class ThumbListView(APIView):
    @extend_schema(responses=ThumbListSerializer)
    def get(self, request, session_id):
        """How many, whether you gave one, and who, oldest first."""
        session = readable_session(request, session_id)
        relations = relations_of(request.user)
        thumbs = list(thumbs_for(request.user).filter(session=session).select_related("user__profile"))
        return Response({
            "thumbs": len(thumbs),
            "mine": any(t.user_id == request.user.pk for t in thumbs),
            "names": [author_name(request.user, t.user, relations) for t in thumbs],
            "can_react": reactable_sessions(request.user).filter(pk=session.pk).exists(),
        })


def comment_data(request, comment, session, relations):
    author = comment.author
    shown = shows_name(request.user, author, relations)
    return {
        "id": comment.pk,
        "author_id": author.pk if shown else None,
        "author_name": author_name(request.user, author, relations),
        "author_avatar_url": avatar_url(request, author.pk) if shown and can_see_avatar(request.user, author) else "",
        "mine": author.pk == request.user.pk,
        "can_delete": can_delete(request.user, comment, session),
        "text": comment.text,
        "created_at": comment.created_at,
    }


class CommentListView(APIView):
    throttle_scope = "comment"

    def get_throttles(self):
        return [ScopedRateThrottle()] if self.request.method == "POST" else []

    @extend_schema(responses=CommentSerializer(many=True))
    def get(self, request, session_id):
        """The comments under a session, oldest first."""
        session = readable_session(request, session_id)
        relations = relations_of(request.user)
        comments = comments_for(request.user).filter(session=session).select_related("author__profile")
        return Response([comment_data(request, c, session, relations) for c in comments])

    @extend_schema(request=CommentSerializer, responses={201: CommentSerializer})
    def post(self, request, session_id):
        """Write a comment. The session's owner is told, unless they wrote it."""
        session = readable_session(request, session_id, react=True)
        serializer = CommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        text = serializer.validated_data["text"]
        if not text:
            raise ValidationError({"text": [gettext("Write something first")]})
        comment = Comment.objects.create(session=session, author=request.user, text=text)
        notify.comment_written(comment, session)
        return Response(comment_data(request, comment, session, relations_of(request.user)), status=status.HTTP_201_CREATED)


class CommentDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, comment_id):
        """Delete a comment: its author, the session's owner, or a coach or admin of a team the owner is in."""
        comment = Comment.objects.select_related("session").filter(pk=comment_id).first()
        if comment is None or not readable_sessions(request.user).filter(pk=comment.session_id).exists():
            raise NotFound()
        if not can_delete(request.user, comment, comment.session):
            raise PermissionDenied(gettext("Only the author, the archer and their coaches can delete a comment"))
        comment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class OwnSocialView(APIView):
    @extend_schema(responses=OwnSocialSerializer(many=True))
    def get(self, request):
        """Your sessions that have at least one thumbs up or comment, for the cards of your own sessions (the phone knows
        the sessions, not what others did with them)."""
        ids = list(active_own_sessions(request.user).values_list("pk", flat=True))
        return Response([{"session": pk, **social} for pk, social in social_for(request.user, ids).items()])
