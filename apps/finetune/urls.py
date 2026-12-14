from django.urls import path

from .views import ExportView

urlpatterns = [
    path("novels/<uuid:novel_id>/export/", ExportView.as_view(), name="novel-export"),
]
