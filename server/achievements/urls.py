from django.urls import path

from . import views

urlpatterns = [
    path("me/achievements/", views.OwnAchievementsView.as_view()),
]
