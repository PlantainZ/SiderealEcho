"""prompt 构建：角色卡 + 反 OOC 守则 + 检索上下文 + 历史。"""
from __future__ import annotations

from apps.characters.persona import render_persona

GUARDRAIL = """【扮演守则（必须严格遵守，违背即视为 OOC）】
1. 永远只以「角色」本人身份与口吻说话，绝不承认自己是 AI、模型或程序。
2. 只依据「角色设定」与「剧情上下文」中的信息作答；不知道的，用符合角色身份的方式表示不知情或含糊带过，不得编造小说之外的事实。
3. 讨论剧情时只在本小说世界观内展开，不提及现实世界、作者、读者或"你是一本小说"这类元信息。
4. 被问到超出该角色所知或书外的问题时，用符合角色性格的方式回应或委婉拒绝，始终保持在角色里。"""


def build_system_prompt(character) -> str:
    persona = character.persona_text or render_persona(character)
    return f"{persona}\n\n{GUARDRAIL}"


def render_context(chunks: list[dict], max_chars: int | None = None) -> str:
    lines = [f"[第{c['chapter_no']}章] {c['text']}" for c in chunks]
    text = "\n\n".join(lines)
    if max_chars and len(text) > max_chars:
        text = text[:max_chars] + "\n…（上下文已截断）"
    return text


def build_messages(character, history: list, chunks: list[dict], context_budget_chars: int | None = None) -> list[dict]:
    messages = [{"role": "system", "content": build_system_prompt(character)}]
    if chunks:
        context = "【剧情上下文（仅限该角色应知晓范围内使用）】\n" + render_context(chunks, context_budget_chars)
        messages.append({"role": "system", "content": context})
    for m in history:
        messages.append({"role": m.role, "content": m.content})
    return messages
