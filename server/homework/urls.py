from datetime import date

from django.urls import path, register_converter

from . import views


class DayConverter:
    regex = r"\d{4}-\d{2}-\d{2}"

    def to_python(self, value):
        return date.fromisoformat(value)  # a date that does not exist is a ValueError: 404

    def to_url(self, value):
        return value.isoformat() if isinstance(value, date) else value


register_converter(DayConverter, "day")

urlpatterns = [
    path("homework/", views.HomeworkListView.as_view()),
    path("homework/groups/<uuid:group>/", views.HomeworkGroupView.as_view()),
    path("homework/<uuid:uid>/", views.HomeworkDetailView.as_view()),
    path("homework/<uuid:uid>/ticks/<day:day>/", views.HomeworkTickView.as_view()),
]
