from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from rest_framework.permissions import IsAdminUser
from drf_spectacular.views import SpectacularAPIView

from core.web import WebTokenBlacklistView, WebTokenObtainPairView, WebTokenRefreshView, web_app

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("core.urls")),
    path("api/", include("equipment.urls")),
    path("api/", include("targets.urls")),
    path("api/", include("training.urls")),
    path("api/", include("notes.urls")),
    path("api/", include("evaluations.urls")),
    path("api/", include("checklists.urls")),
    path("api/", include("homework.urls")),
    path("api/", include("badges.urls")),
    path("api/", include("achievements.urls")),
    path("api/", include("privacy.urls")),
    path("api/", include("media.urls")),
    path("api/", include("push.urls")),
    # With the header X-Fletchr-Client: web the refresh token lives in an HttpOnly cookie (core/web.py).
    path("api/token/", WebTokenObtainPairView.as_view()),
    path("api/token/refresh/", WebTokenRefreshView.as_view()),
    path("api/token/blacklist/", WebTokenBlacklistView.as_view()),
    path("api/schema/", SpectacularAPIView.as_view(permission_classes=[IsAdminUser])),
    # Coach tools in the browser (specs/design/web-coach-tools.md): files from WhiteNoise, any other path is the app.
    path("", RedirectView.as_view(url="/web/")),
    path("web/", web_app),
    path("web/<path:rest>", web_app),
]
