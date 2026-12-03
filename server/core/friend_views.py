"""Routes for finding people and friend requests. Who may find and ask whom is in `friends.py`."""

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from achievements.serializers import AchievementSerializer, listed
from badges.serializers import HeldBadgeSerializer, held_by
from push import notify

from . import friends
from .access import archers_visible_to, can_see_avatar, can_see_equipment, openable_person
from .models import Block, Friendship, User, display_name
from .serializers import ClubSerializer, avatar_url, clubs_of

STATES = ["none", "friend", "sent", "received"]


class PersonSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    avatar_url = serializers.CharField(help_text="Empty without a picture or when it is not shown to you")
    state = serializers.ChoiceField(choices=STATES, help_text="Where you stand: none, friend, sent (you asked), received (they asked)")
    request = serializers.IntegerField(allow_null=True, help_text="The id of the friendship or request, null for none")


class PersonProfileSerializer(PersonSerializer):
    relation = serializers.ChoiceField(choices=["me", "coaches", "team", "friends"], allow_null=True, help_text="How you stand to them; null for nobody")
    can_ask = serializers.BooleanField(help_text="You may send them a friend request (when `state` is none)")
    coach_view = serializers.BooleanField(help_text="You coach them: the page adds statistics, evaluations, coach notes, details and the archer menu")
    equipment = serializers.BooleanField(help_text="Their equipment level reaches you (or you coach them, or it is you): the page shows bows and arrows")
    blocked = serializers.BooleanField(help_text="You blocked them. Seen only inside a shared team: outside, a block hides the page")
    can_block = serializers.BooleanField(help_text="You may block them: an account other than yours")
    badges = HeldBadgeSerializer(many=True, help_text="Badges their coaches awarded them, oldest first")
    achievements = AchievementSerializer(many=True, help_text="Achievements Fletchr awarded them, oldest first; the session ids only on your own")
    clubs = ClubSerializer(many=True, help_text="Their clubs, in the order of their memberships; seen by whoever sees their name")


class BlockedSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class FriendsSerializer(serializers.Serializer):
    friends = PersonSerializer(many=True)
    received = PersonSerializer(many=True)
    sent = PersonSerializer(many=True)


class AskSerializer(serializers.Serializer):
    user = serializers.IntegerField()


def person_data(request, person, state, request_id):
    # The name: the search shows only people whose name the viewer may see, and a request shows the asker's name to the
    # person asked (they cannot decide otherwise) and the asked person's to the asker (who found them).
    return {
        "id": person.pk,
        "name": display_name(person),
        "avatar_url": avatar_url(request, person.pk) if can_see_avatar(request.user, person) else "",
        "state": state,
        "request": request_id,
    }


def people_data(request, people):
    states = friends.state_of(request.user, people)
    return [person_data(request, p, *states.get(p.pk, ("none", None))) for p in people]


class PeopleView(APIView):
    @extend_schema(parameters=[OpenApiParameter("q", str, description="At least 2 characters of the name")], responses=PersonSerializer(many=True))
    def get(self, request):
        """People whose name contains `q` and whom you may ask: who shows their name to everyone (adults only), and
        teammates and friends whose name you see. At most 20, by name."""
        return Response(people_data(request, list(friends.search(request.user, request.query_params.get("q", "")))))


class PersonView(APIView):
    @extend_schema(responses=PersonProfileSerializer)
    def get(self, request, user_id):
        """Who this is, for their profile page: someone whose name you see (a teammate as their profile allows, a friend,
        anyone who shows their name to everyone). Otherwise 404. Their sessions: `/api/people/<id>/sessions/`."""
        person, relation = openable_person(request.user, user_id)
        if person is None:
            raise NotFound()
        state, request_id = friends.state_of(request.user, [person]).get(person.pk, ("none", None))
        me = person.pk == request.user.pk
        return Response({
            **person_data(request, person, state, request_id),
            "relation": relation,
            "can_ask": not me and not person.is_managed and state == "none" and friends.may_ask(request.user, person),
            "coach_view": not me and archers_visible_to(request.user).filter(pk=person.pk).exists(),
            "equipment": can_see_equipment(request.user, person),
            "blocked": Block.objects.filter(blocker=request.user, blocked=person).exists(),
            "can_block": not me and not person.is_managed,
            "badges": held_by([person.pk]).get(person.pk, []),
            "achievements": listed(person.pk, sessions=me),
            "clubs": clubs_of(person, {"request": request}),
        })


class BlockView(APIView):
    @extend_schema(request=None, responses={204: None})
    def put(self, request, user_id):
        """Block someone whose profile you may open (specs/design/blocking.md). Ends a friendship or open request between
        you. Outside a shared team you then see nothing of each other. Nobody is told. Repeatable."""
        if Block.objects.filter(blocker=request.user, blocked_id=user_id).exists():
            return Response(status=status.HTTP_204_NO_CONTENT)
        person, _ = openable_person(request.user, user_id)
        if person is None or person.pk == request.user.pk or person.is_managed:
            raise NotFound()
        with transaction.atomic():
            Friendship.objects.filter(Q(from_user=request.user, to_user=person) | Q(from_user=person, to_user=request.user)).delete()
            Block.objects.get_or_create(blocker=request.user, blocked=person)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={204: None})
    def delete(self, request, user_id):
        """Lift your block. A block the other person made stays. Repeatable."""
        Block.objects.filter(blocker=request.user, blocked_id=user_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class BlockListView(APIView):
    @extend_schema(responses=BlockedSerializer(many=True))
    def get(self, request):
        """The people you blocked, newest first, to lift a block in Settings."""
        rows = Block.objects.filter(blocker=request.user).select_related("blocked__profile").order_by("-created_at", "-pk")
        return Response([{"id": b.blocked_id, "name": display_name(b.blocked)} for b in rows])


class FriendsView(APIView):
    @extend_schema(responses=FriendsSerializer)
    def get(self, request):
        """Your friends, the requests you received and the ones you sent, newest first."""
        me = request.user
        rows = Friendship.objects.filter(Q(from_user=me) | Q(to_user=me)).select_related("from_user__profile", "to_user__profile").order_by("-created_at")
        out = {"friends": [], "received": [], "sent": []}
        for f in rows:
            other = f.to_user if f.from_user_id == me.pk else f.from_user
            if f.accepted_at:
                out["friends"].append(person_data(request, other, "friend", f.pk))
            elif f.from_user_id == me.pk:
                out["sent"].append(person_data(request, other, "sent", f.pk))
            else:
                out["received"].append(person_data(request, other, "received", f.pk))
        out["friends"].sort(key=lambda p: p["name"].lower())
        return Response(out)


class FriendRequestListView(APIView):
    throttle_scope = "friend_request"
    throttle_classes = [ScopedRateThrottle]

    @extend_schema(request=AskSerializer, responses={201: PersonSerializer, 200: PersonSerializer})
    def post(self, request):
        """Ask someone to be your friend. When they asked you already, this accepts their request (200). Someone you may
        not ask gives the same 404 as an id that does not exist."""
        data = AskSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        person = User.objects.filter(pk=data.validated_data["user"]).select_related("profile").first()
        if person is None or not friends.may_ask(request.user, person):
            raise NotFound()
        with transaction.atomic():
            existing = friends.pair(request.user, person)
            if existing and existing.accepted_at:
                raise ValidationError({"user": [gettext("You are friends already")]})
            if existing and existing.from_user_id == request.user.pk:
                raise ValidationError({"user": [gettext("You asked already")]})
            if existing:
                existing.accepted_at = timezone.now()
                existing.save(update_fields=["accepted_at"])
                notify.friend_accepted(existing)
                return Response(person_data(request, person, "friend", existing.pk))
            try:
                with transaction.atomic():
                    f = Friendship.objects.create(from_user=request.user, to_user=person)
            except IntegrityError:  # the other side asked at the same moment
                raise ValidationError({"user": [gettext("You asked already")]})
            notify.friend_asked(f)
        return Response(person_data(request, person, "sent", f.pk), status=status.HTTP_201_CREATED)


def open_request(request_id):
    f = Friendship.objects.select_related("from_user__profile", "to_user__profile").filter(pk=request_id, accepted_at__isnull=True).first()
    if f is None:
        raise NotFound()
    return f


class FriendRequestAcceptView(APIView):
    @extend_schema(request=None, responses=PersonSerializer)
    def post(self, request, request_id):
        """Accept a request you received."""
        f = open_request(request_id)
        if f.to_user_id != request.user.pk:
            raise NotFound()
        f.accepted_at = timezone.now()
        f.save(update_fields=["accepted_at"])
        notify.friend_accepted(f)
        return Response(person_data(request, f.from_user, "friend", f.pk))


class FriendRequestDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request, request_id):
        """Decline a request you received, take back one you sent, or end a friendship (either side). Nobody is told."""
        f = Friendship.objects.filter(pk=request_id).first()
        if f is None or request.user.pk not in (f.from_user_id, f.to_user_id):
            raise NotFound()
        f.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
