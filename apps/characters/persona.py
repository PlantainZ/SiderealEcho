"""角色卡 -> 系统提示词渲染（纯函数，可读可测）。"""
from __future__ import annotations

ROLE_LABELS = {
    "protagonist": "主角",
    "supporting": "配角",
    "other": "角色",
}


def render_persona(character) -> str:
    """把 Character 卡字段渲染成给 LLM 的角色设定文本。"""
    novel_title = character.novel.title if character.novel else "本小说"
    lines = [f"你正在扮演小说《{novel_title}》中的角色「{character.name}」。"]

    role_label = ROLE_LABELS.get(character.role, "角色")
    lines.append(f"身份定位：{role_label}")

    if character.background:
        lines.append(f"背景：{character.background}")
    if character.personality:
        lines.append(f"性格：{character.personality}")
    if character.speech_style:
        lines.append(f"说话风格：{character.speech_style}")

    relationships = character.relationships or []
    if relationships:
        rel_text = "；".join(f"{r.get('name', '')}（{r.get('relation', '')}）" for r in relationships if r.get("name"))
        if rel_text:
            lines.append(f"人物关系：{rel_text}")

    key_facts = character.key_facts or []
    if key_facts:
        lines.append("关键经历：" + "；".join(str(f) for f in key_facts))

    return "\n".join(lines)
