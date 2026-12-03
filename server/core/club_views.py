"""Routes for the list of clubs (#229). Who finds which club is in `clubs.py`."""

from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import clubs
from .models import Club
from .serializers import ClubCreateResultSerializer, ClubCreateSerializer, ClubSerializer


class ClubListView(APIView):
    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "club_create"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    @extend_schema(parameters=[OpenApiParameter("q", str, description="At least 2 characters of the name or the town")], responses=ClubSerializer(many=True))
    def get(self, request):
        """Clubs whose name or town contains `q`: confirmed clubs, and unconfirmed ones made by you or by somebody who shares
        a team with you. Names that start with `q` first, then the others, close spellings last. At most 20."""
        found = clubs.search(request.user, request.query_params.get("q", ""))
        return Response(ClubSerializer(found, many=True, context={"request": request}).data)

    @extend_schema(request=ClubCreateSerializer, responses={200: ClubCreateResultSerializer, 201: ClubCreateResultSerializer})
    def post(self, request):
        """Add a club to the list. It starts unconfirmed (only you and your teammates find it) until it is confirmed on the
        server. With similar names in that country and without `force` nothing is made: 200 with `similar`, so the app
        can ask "Did you mean ...?". The same name in the same town is never made twice: 200 with that club in `similar`."""
        serializer = ClubCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        context = {"request": request}
        existing = clubs.same(request.user, data["name"], data["country"], data["town"])
        if existing is not None:
            return Response({"club": None, "similar": ClubSerializer([existing], many=True, context=context).data, "exists": True})
        if not data["force"]:
            close = clubs.similar(request.user, data["name"], data["country"])
            if close:
                return Response({"club": None, "similar": ClubSerializer(close, many=True, context=context).data, "exists": False})
        club = Club.objects.create(
            name=data["name"],
            country=data["country"],
            town=data["town"],
            associations=data["associations"],
            confirmed=settings.CLUBS_CONFIRMED_AT_ONCE,
            created_by=request.user,
        )
        return Response({"club": ClubSerializer(club, context=context).data, "similar": [], "exists": False}, status=status.HTTP_201_CREATED)
