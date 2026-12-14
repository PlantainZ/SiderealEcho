"""characters 视图：某小说的角色列表/手动新增，以及单角色详情/编辑/删除。"""
from django.shortcuts import get_object_or_404
from rest_framework import generics

from apps.library.models import Novel
from .models import Character, CharacterSource
from .serializers import CharacterSerializer


class CharacterListCreateView(generics.ListCreateAPIView):
    serializer_class = CharacterSerializer

    def get_queryset(self):
        return Character.objects.filter(novel_id=self.kwargs["novel_id"]).order_by("created_at")

    def perform_create(self, serializer):
        novel = get_object_or_404(Novel, pk=self.kwargs["novel_id"])
        instance = serializer.save(novel=novel, source=CharacterSource.MANUAL, is_approved=True)
        instance.refresh_persona()


class CharacterDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Character.objects.all()
    serializer_class = CharacterSerializer

    def perform_update(self, serializer):
        instance = serializer.save()
        instance.refresh_persona()
