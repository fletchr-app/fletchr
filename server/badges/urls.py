from django.urls import path

from . import views

urlpatterns = [
    path("teams/<int:team_id>/badges/", views.TeamBadgesView.as_view()),
    path("badges/<int:pk>/", views.BadgeDetailView.as_view()),
    path("badges/<int:pk>/awards/<int:user_id>/", views.AwardView.as_view()),
    path("people/<int:user_id>/awardable-badges/", views.AwardableView.as_view()),
]
