"""library 视图：小说上传/列表/详情/删除/处理，以及 health 自检。"""
from __future__ import annotations

import importlib.util
import os
import re

from django.http import JsonResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.llm import get_config, get_llm
from .models import Novel, NovelStatus, Task, TaskKind, TaskStatus
from .serializers import NovelSerializer, TaskSerializer

ALLOWED_FORMATS = {"pdf", "docx", "txt"}


def detect_format(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    return ext if ext in ALLOWED_FORMATS else ""


def safe_filename(filename: str) -> str:
    """去掉路径分隔符与非法字符，只保留安全文件名。"""
    name = os.path.basename(filename).strip()
    name = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", "_", name)
    return name or "upload"


class NovelViewSet(viewsets.ModelViewSet):
    queryset = Novel.objects.all().order_by("-created_at")
    serializer_class = NovelSerializer
    http_method_names = ["get", "post", "delete", "head", "options"]

    def create(self, request, *args, **kwargs):
        file = request.FILES.get("file")
        if not file:
            return Response({"detail": "缺少上传文件字段 file"}, status=status.HTTP_400_BAD_REQUEST)

        fmt = detect_format(file.name)
        if not fmt:
            return Response(
                {"detail": f"不支持的文件格式，仅支持 {sorted(ALLOWED_FORMATS)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        title = (request.data.get("title") or "").strip() or os.path.splitext(file.name)[0]
        novel = Novel(title=title, file_format=fmt, status=NovelStatus.UPLOADED)
        novel.save()

        try:
            novel.ensure_dirs()
            fname = safe_filename(file.name)
            with open(novel.source_dir / fname, "wb") as fh:
                for chunk in file.chunks():
                    fh.write(chunk)
            novel.source_file = f"source/{fname}"
            novel.save(update_fields=["source_file"])
        except Exception:
            novel.remove_local_dir()
            novel.delete()
            raise

        Task.objects.create(novel=novel, kind=TaskKind.FULL_PIPELINE, status=TaskStatus.PENDING)
        return Response(NovelSerializer(novel).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        instance.remove_local_dir()
        instance.delete()

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        novel = self.get_object()
        if Task.objects.filter(novel=novel, status__in=[TaskStatus.PENDING, TaskStatus.RUNNING]).exists():
            return Response({"detail": "已有进行中的任务"}, status=status.HTTP_409_CONFLICT)
        task = Task.objects.create(novel=novel, kind=TaskKind.FULL_PIPELINE, status=TaskStatus.PENDING)
        return Response(TaskSerializer(task).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["get"])
    def tasks(self, request, pk=None):
        novel = self.get_object()
        return Response(TaskSerializer(novel.tasks.all(), many=True).data)


def health(request):
    """自检：报告配置与 LLM 连通性、embedding 可用性（不加载重模型）。"""
    cfg = get_config()
    result = {
        "status": "ok",
        "llm": {
            "provider": cfg["llm"]["provider"],
            "models": cfg["llm"]["models"],
            "reachable": None,
            "error": None,
        },
        "embedding": {
            "provider": cfg["embedding"]["provider"],
            "model": cfg["embedding"]["model"],
            "dimension": cfg["embedding"].get("dimension"),
            "available": None,
            "error": None,
        },
        "storage": {"data_dir": cfg["storage"]["data_dir_abs"]},
        "time": timezone.now().isoformat(),
    }

    try:
        result["llm"]["reachable"] = get_llm().ping()
    except Exception as exc:  # noqa: BLE001
        result["llm"]["reachable"] = False
        result["llm"]["error"] = str(exc)

    if cfg["embedding"]["provider"] == "local":
        result["embedding"]["available"] = importlib.util.find_spec("sentence_transformers") is not None
        if not result["embedding"]["available"]:
            result["embedding"]["error"] = "未安装 sentence-transformers（见 requirements-optional.txt）"
    else:
        result["embedding"]["available"] = True

    return JsonResponse(result)
