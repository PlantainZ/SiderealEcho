from django.urls import path

from .views import ChapterListView, SummaryListView

urlpatterns = [
    path("novels/<uuid:novel_id>/chapters/", ChapterListView.as_view(), name="novel-chapters"),
    path("novels/<uuid:novel_id>/summaries/", SummaryListView.as_view(), name="novel-summaries"),
]
