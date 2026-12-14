"""characters 应用：Character（角色卡，含渲染后的 persona 系统提示词）。"""
import uuid

from django.db import models

from apps.library.models import Novel


class CharacterRole(models.TextChoices):
    PROTAGONIST = "protagonist", "主角"
    SUPPORTING = "supporting", "配角"
    OTHER = "other", "其他"


class CharacterSource(models.TextChoices):
    AUTO = "auto", "自动抽取"
    MANUAL = "manual", "人工录入"


class Character(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    novel = models.ForeignKey(Novel, on_delete=models.CASCADE, related_name="characters")
    name = models.CharField("姓名", max_length=120)
    aliases = models.JSONField("别名", default=list, blank=True)
    role = models.CharField("定位", max_length=20, choices=CharacterRole.choices, default=CharacterRole.OTHER)
    personality = models.TextField("性格", blank=True)
    speech_style = models.TextField("说话风格", blank=True)
    background = models.TextField("背景", blank=True)
    relationships = models.JSONField("人物关系", default=list, blank=True)  # [{name, relation}]
    key_facts = models.JSONField("关键经历", default=list, blank=True)
    first_chapter = models.PositiveIntegerField("首次出场章节", null=True, blank=True)
    last_chapter = models.PositiveIntegerField("最后出场章节", null=True, blank=True)
    is_approved = models.BooleanField("已审核", default=False)
    source = models.CharField("来源", max_length=10, choices=CharacterSource.choices, default=CharacterSource.AUTO)
    persona_text = models.TextField("渲染后的角色设定（系统提示词）", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "角色"
        verbose_name_plural = "角色"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["novel", "name"], name="uniq_novel_character_name"),
        ]

    def __str__(self) -> str:
        return f"{self.name}（{self.novel.title}）"

    def refresh_persona(self) -> None:
        from .persona import render_persona

        self.persona_text = render_persona(self)
        self.save(update_fields=["persona_text", "updated_at"])
