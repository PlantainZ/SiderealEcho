"""微调数据导出与对话日志落盘。

数据来源统一为数据库（Message/Conversation），格式转换均为纯函数、可单测。
"""
from __future__ import annotations

import json

from django.utils import timezone


def build_conversation_records(novel) -> list[dict]:
    records = []
    for conv in novel.conversations.all().order_by("created_at"):
        messages = [
            {"role": m.role, "content": m.content, "rating": m.rating, "sources": m.sources}
            for m in conv.messages.order_by("created_at")
        ]
        records.append(
            {
                "novel_id": str(novel.id),
                "character_id": str(conv.character_id),
                "character_name": conv.character.name,
                "system": conv.system_prompt_snapshot,
                "messages": messages,
            }
        )
    return records


def filter_records(records: list[dict], quality: str) -> list[dict]:
    """质量门：quality='up' 时只保留「至少一条助手消息被赞、且无被踩」的会话。"""
    if quality != "up":
        return records
    out = []
    for r in records:
        ratings = [m.get("rating") for m in r["messages"] if m["role"] == "assistant"]
        if ratings and "up" in ratings and "down" not in ratings:
            out.append(r)
    return out


def to_sharegpt(records: list[dict]) -> list[dict]:
    out = []
    for r in records:
        convo = [{"from": "system", "value": r["system"]}]
        for m in r["messages"]:
            convo.append({"from": "human" if m["role"] == "user" else "gpt", "value": m["content"]})
        out.append({"conversations": convo})
    return out


def to_alpaca(records: list[dict]) -> list[dict]:
    out = []
    for r in records:
        msgs = r["messages"]
        for i, m in enumerate(msgs):
            if m["role"] == "assistant" and i > 0 and msgs[i - 1]["role"] == "user":
                out.append({"instruction": r["system"], "input": msgs[i - 1]["content"], "output": m["content"]})
    return out


def to_chatml(records: list[dict]) -> str:
    lines = []
    for r in records:
        lines.append("<|im_start|>system\n" + r["system"] + "<|im_end|>")
        for m in r["messages"]:
            role = "user" if m["role"] == "user" else "assistant"
            lines.append(f"<|im_start|>{role}\n" + m["content"] + "<|im_end|>")
        lines.append("")
    return "\n".join(lines)


def to_characters(novel) -> list[dict]:
    out = []
    for c in novel.characters.filter(is_approved=True).order_by("created_at"):
        out.append({"name": c.name, "aliases": c.aliases, "role": c.role, "persona": c.persona_text})
    return out


def write_conversation_log(conversation) -> None:
    """把完整会话快照写入 data/<novel>/conversations/<conv>.jsonl（可审计、可迁移）。"""
    record = {
        "version": 1,
        "ts": timezone.now().isoformat(),
        "novel_id": str(conversation.novel_id),
        "character_id": str(conversation.character_id),
        "character_name": conversation.character.name,
        "system": conversation.system_prompt_snapshot,
        "messages": [
            {"role": m.role, "content": m.content, "sources": m.sources, "rating": m.rating}
            for m in conversation.messages.order_by("created_at")
        ],
    }
    path = conversation.novel.conversations_dir / f"{conversation.id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
