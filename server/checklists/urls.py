from django.urls import path

from . import views

urlpatterns = [
    path("teams/<int:team_id>/checklist-templates/", views.TemplateListView.as_view()),
    path("checklist-templates/", views.CoachedTemplatesView.as_view()),
    path("checklist-starters/", views.StarterListView.as_view()),
    path("checklist-templates/<int:pk>/", views.TemplateDetailView.as_view()),
    path("checklist-templates/<int:pk>/pdf/", views.TemplatePdfView.as_view()),
    path("checklist-documents/<uuid:document_id>/file/", views.DocumentFileView.as_view()),
    path("checklists/", views.ChecklistListView.as_view()),
    path("checklists/<uuid:uid>/", views.ChecklistDetailView.as_view()),
    path("checklists/<uuid:uid>/entries/<str:item>/", views.EntryView.as_view()),
    path("checklists/<uuid:uid>/notes/<str:section>/", views.NoteView.as_view()),
]
