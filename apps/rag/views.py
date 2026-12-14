"""rag 视图：章节列表、章节摘要。"""
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.library.models import Novel
from . import io
from .serializers import ChapterSummarySerializer


class ChapterListView(APIView):
    def get(self, request, novel_id):
        novel = get_object_or_404(Novel, pk=novel_id)
        chapters = io.load_jsonl(novel.text_dir / "chapters.jsonl")
        data = [
            {"no": ch["no"], "title": ch["title"], "char_count": len(ch["text"])}
            for ch in chapters
        ]
        return Response(data)


class SummaryListView(APIView):
    def get(self, request, novel_id):
        novel = get_object_or_404(Novel, pk=novel_id)
        qs = novel.chapter_summaries.all().order_by("chapter_no")
        return Response(ChapterSummarySerializer(qs, many=True).data)
