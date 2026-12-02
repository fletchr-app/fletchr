from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from .rules import progress
from .serializers import OwnAchievementsSerializer, listed


class OwnAchievementsView(APIView):
    """Your achievements with the sessions that reached them, and where you stand towards the next ones. Someone else's
    achievements are in their profile (`/api/people/<id>/`)."""

    @extend_schema(responses=OwnAchievementsSerializer)
    def get(self, request):
        return Response(OwnAchievementsSerializer({"achievements": listed(request.user.pk), "progress": progress(request.user.pk)}).data)
