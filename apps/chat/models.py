"""chat 应用：Conversation（会话）与 Message（消息）。"""
import uuid

from django.db import models

from apps.characters.models import Character
from apps.library.models import Novel


class MessageRole(models.TextChoices):
    USER = "user", "用户"
    ASSISTANT = "assistant", "助手"


class MessageRating(models.TextChoices):
    UP = "up", "赞"
    DOWN = "down", "踩"


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    novel = models.ForeignKey(Novel, on_delete=models.CASCADE, related_name="conversations")
    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField("标题", max_length=255, blank=True)
    system_prompt_snapshot = models.TextField("角色设定快照", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "会话"
        verbose_name_plural = "会话"
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"{self.character.name} · {self.title or self.id}"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField("角色", max_length=10, choices=MessageRole.choices)
    content = models.TextField("内容")
    sources = models.JSONField("检索来源", default=list, blank=True)
    rating = models.CharField("评分", max_length=10, choices=MessageRating.choices, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "消息"
        verbose_name_plural = "消息"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.role}: {self.content[:30]}"
