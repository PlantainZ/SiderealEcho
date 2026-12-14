"""任务分发与执行：把 Task.kind 映射到 rag.pipeline 的处理函数。"""
from __future__ import annotations

from django.utils import timezone

from apps.rag import pipeline
from .models import NovelStatus, Task, TaskKind, TaskStatus

# kind -> 执行期间小说所处的状态
_KIND_NOVEL_STATUS = {
    TaskKind.PARSE: NovelStatus.PARSING,
    TaskKind.CHUNK: NovelStatus.CHUNKING,
    TaskKind.EMBED: NovelStatus.EMBEDDING,
    TaskKind.SUMMARIZE: NovelStatus.EXTRACTING,
    TaskKind.EXTRACT: NovelStatus.EXTRACTING,
    TaskKind.FULL_PIPELINE: NovelStatus.PARSING,
}

HANDLERS = {
    TaskKind.PARSE: pipeline.run_parse,
    TaskKind.CHUNK: pipeline.run_chunk,
    TaskKind.EMBED: pipeline.run_embed,
    TaskKind.SUMMARIZE: pipeline.run_summarize,
    TaskKind.EXTRACT: pipeline.run_extract,
    TaskKind.FULL_PIPELINE: pipeline.run_full_pipeline,
}


def execute_task(task: Task) -> None:
    """执行一个任务并回写状态/进度。"""
    novel = task.novel
    task.status = TaskStatus.RUNNING
    task.started_at = timezone.now()
    task.save(update_fields=["status", "started_at"])

    novel.status = _KIND_NOVEL_STATUS.get(task.kind, NovelStatus.PARSING)
    novel.save(update_fields=["status"])

    def progress(pct: int, msg: str) -> None:
        task.progress = max(0, min(100, int(pct)))
        task.message = msg
        novel.status_message = msg
        task.save(update_fields=["progress", "message"])
        novel.save(update_fields=["status_message"])

    handler = HANDLERS.get(task.kind)
    if handler is None:
        _fail(task, novel, f"未知任务类型: {task.kind}")
        return

    try:
        handler(novel, progress)
    except Exception as exc:  # noqa: BLE001 - 任何异常都落到任务失败态，保证可读
        _fail(task, novel, str(exc))
        return

    task.status = TaskStatus.DONE
    task.progress = 100
    task.message = "完成"
    task.error = ""
    task.finished_at = timezone.now()
    task.save()
    if novel.status != NovelStatus.FAILED:
        novel.status = NovelStatus.READY
        novel.status_message = "就绪"
        novel.save(update_fields=["status", "status_message"])


def _fail(task: Task, novel: Novel, error: str) -> None:
    task.status = TaskStatus.FAILED
    task.error = error
    task.finished_at = timezone.now()
    task.save(update_fields=["status", "error", "finished_at"])
    novel.status = NovelStatus.FAILED
    novel.status_message = error
    novel.save(update_fields=["status", "status_message"])
