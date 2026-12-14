"""rag 应用：ChapterSummary（章节摘要），其余引擎逻辑为纯 Python 模块。"""
from django.db import models

from apps.library.models import Novel


class ChapterSummary(models.Model):
    novel = models.ForeignKey(Novel, on_delete=models.CASCADE, related_name="chapter_summaries")
    chapter_no = models.PositiveIntegerField("章节序号")
    title = models.CharField("章节标题", max_length=255, blank=True)
    summary = models.TextField("摘要", blank=True)
    key_events = models.JSONField("关键事件", default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "章节摘要"
        verbose_name_plural = "章节摘要"
        ordering = ["chapter_no"]
        constraints = [
            models.UniqueConstraint(fields=["novel", "chapter_no"], name="uniq_novel_chapter_summary"),
        ]

    def __str__(self) -> str:
        return f"{self.novel.title} 第{self.chapter_no}章"
