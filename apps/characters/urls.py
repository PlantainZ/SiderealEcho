from django.urls import path

from .views import CharacterDetailView, CharacterListCreateView

urlpatterns = [
    path("novels/<uuid:novel_id>/characters/", CharacterListCreateView.as_view(), name="character-list"),
    path("characters/<uuid:pk>/", CharacterDetailView.as_view(), name="character-detail"),
]
