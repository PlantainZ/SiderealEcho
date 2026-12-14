"""finetune 视图：导出微调数据集。"""
from __future__ import annotations

import json

from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.library.models import Novel
from .exporters import (
    build_conversation_records,
    filter_records,
    to_alpaca,
    to_characters,
    to_chatml,
    to_sharegpt,
)


class ExportView(APIView):
    def get(self, request, novel_id):
        novel = get_object_or_404(Novel, pk=novel_id)
        fmt = request.query_params.get("fmt", "sharegpt")
        quality = request.query_params.get("quality", "all")

        records = build_conversation_records(novel)
        records = filter_records(records, quality)

        if fmt == "sharegpt":
            body = "\n".join(json.dumps(x, ensure_ascii=False) for x in to_sharegpt(records))
            content_type, ext = "application/json", "jsonl"
        elif fmt == "alpaca":
            body = "\n".join(json.dumps(x, ensure_ascii=False) for x in to_alpaca(records))
            content_type, ext = "application/json", "jsonl"
        elif fmt == "chatml":
            body = to_chatml(records)
            content_type, ext = "text/plain", "txt"
        elif fmt == "characters":
            body = "\n".join(json.dumps(x, ensure_ascii=False) for x in to_characters(novel))
            content_type, ext = "application/json", "jsonl"
        else:
            return Response({"detail": "fmt 可选 sharegpt / alpaca / chatml / characters"}, status=400)

        response = HttpResponse(body, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{novel.id}-{fmt}.{ext}"'
        return response
