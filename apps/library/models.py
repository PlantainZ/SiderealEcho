"""library 应用：Novel（小说/私域文件夹）与 Task（后台任务）。"""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from django.db import models

from apps.llm.config import get_config


class NovelStatus(models.TextChoices):
    UPLOADED = "uploaded", "已上传"
    PARSING = "parsing", "解析中"
    CHUNKING = "chunking", "切分中"
    EMBEDDING = "embedding", "嵌入中"
    EXTRACTING = "extracting", "抽取中"
    READY = "ready", "就绪"
    FAILED = "failed", "失败"


class TaskKind(models.TextChoices):
    PARSE = "parse", "解析"
    CHUNK = "chunk", "切分"
    EMBED = "embed", "嵌入"
    SUMMARIZE = "summarize", "章节摘要"
    EXTRACT = "extract", "角色抽取"
    FULL_PIPELINE = "full_pipeline", "完整流程"


class TaskStatus(models.TextChoices):
    PENDING = "pending", "待处理"
    RUNNING = "running", "执行中"
    DONE = "done", "完成"
    FAILED = "failed", "失败"


def data_root() -> Path:
    """所有本地数据根目录（data/，绝对路径）。"""
    return Path(get_config()["storage"]["data_dir_abs"])


class Novel(models.Model):
    """一本小说 = 一个个人 RAG 私域（对应 data/<id>/ 文件夹）。"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField("标题", max_length=255)
    file_format = models.CharField("格式", max_length=10)  # pdf / docx / txt
    source_file = models.CharField("原始文件相对路径", max_length=1024, blank=True)
    status = models.CharField("状态", max_length=20, choices=NovelStatus.choices, default=NovelStatus.UPLOADED)
    status_message = models.CharField("当前进度说明", max_length=255, blank=True)
    meta = models.JSONField("元信息", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "小说"
        verbose_name_plural = "小说"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title

    # ---- 本地目录（全部落盘 data/<id>/ 下）----
    @property
    def local_dir(self) -> Path:
        return data_root() / str(self.id)

    @property
    def source_dir(self) -> Path:
        return self.local_dir / "source"

    @property
    def text_dir(self) -> Path:
        return self.local_dir / "text"

    @property
    def chunks_dir(self) -> Path:
        return self.local_dir / "chunks"

    @property
    def index_dir(self) -> Path:
        return self.local_dir / "index"

    @property
    def meta_dir(self) -> Path:
        return self.local_dir / "meta"

    @property
    def conversations_dir(self) -> Path:
        return self.local_dir / "conversations"

    def ensure_dirs(self) -> None:
        for d in (self.source_dir, self.text_dir, self.chunks_dir, self.index_dir, self.meta_dir, self.conversations_dir):
            d.mkdir(parents=True, exist_ok=True)

    def remove_local_dir(self) -> None:
        if self.local_dir.exists():
            shutil.rmtree(self.local_dir, ignore_errors=True)


class Task(models.Model):
    """后台任务，由 `python manage.py run_worker` 单进程轮询消费。"""

    novel = models.ForeignKey(Novel, on_delete=models.CASCADE, related_name="tasks")
    kind = models.CharField("类型", max_length=30, choices=TaskKind.choices)
    status = models.CharField("状态", max_length=20, choices=TaskStatus.choices, default=TaskStatus.PENDING)
    progress = models.PositiveSmallIntegerField("进度", default=0)  # 0-100
    message = models.CharField("进度说明", max_length=255, blank=True)
    error = models.TextField("错误信息", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "任务"
        verbose_name_plural = "任务"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.novel.title} / {self.get_kind_display()} [{self.status}]"
