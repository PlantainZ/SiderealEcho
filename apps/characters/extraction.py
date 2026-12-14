"""角色抽取：逐章让 LLM 抽取角色信息 -> 跨章聚合 -> 写入 Character（不覆盖人工/已审核）。"""
from __future__ import annotations

from apps.llm import LLMError, extract_json, get_config, get_llm
from apps.rag import io
from .models import Character, CharacterSource

_EXTRACT_SYSTEM = "你是小说角色抽取助手。请从给定章节文本中识别出场角色及其信息，只输出 JSON 数组，不要输出其他文字。"

_ROLES = {"protagonist", "supporting", "other"}


def _extract_chapter(llm, model: str, chapter: dict) -> list[dict]:
    text = chapter["text"][:8000]
    user = (
        "从以下章节中抽取角色信息，输出 JSON 数组，每项形如：\n"
        '{"name":"角色名","aliases":["别名"],"role":"protagonist|supporting|other",'
        '"personality":"性格","speech_style":"说话风格",'
        '"relationships":[{"name":"关系对象","relation":"关系"}],'
        '"key_facts":["本章关键事实"]}\n\n'
        f"章节标题：{chapter['title']}\n\n章节内容：\n{text}"
    )
    raw = llm.chat(
        [{"role": "system", "content": _EXTRACT_SYSTEM}, {"role": "user", "content": user}],
        model=model,
        temperature=0.2,
    )
    data = extract_json(raw)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict) and item.get("name")]


def _norm(name) -> str:
    return (name or "").strip()


def _pick_role(roles: set[str]) -> str:
    if "protagonist" in roles:
        return "protagonist"
    if "supporting" in roles:
        return "supporting"
    return "other"


def merge_entries(entries: list[dict]) -> list[dict]:
    """把逐章抽取的零散角色条目按姓名/别名合并为完整角色卡。"""
    persons: dict[str, dict] = {}
    order: list[str] = []

    for e in entries:
        name = _norm(e.get("name"))
        if not name:
            continue
        aliases = {_norm(a) for a in (e.get("aliases") or []) if _norm(a)}

        key = None
        for k, p in persons.items():
            if name == k or name in p["_alias_set"]:
                key = k
                break
        if key is None:
            key = name
            persons[key] = {
                "_alias_set": set(),
                "name": name,
                "aliases": set(),
                "roles": set(),
                "personality": [],
                "speech_style": [],
                "relationships": {},
                "key_facts": set(),
                "first_chapter": e.get("chapter_no"),
                "last_chapter": e.get("chapter_no"),
            }
            order.append(key)

        p = persons[key]
        p["_alias_set"].add(name)
        p["_alias_set"].update(aliases)
        p["aliases"].update(aliases)
        role = e.get("role")
        if role in _ROLES:
            p["roles"].add(role)
        if e.get("personality"):
            p["personality"].append(str(e["personality"]))
        if e.get("speech_style"):
            p["speech_style"].append(str(e["speech_style"]))
        for rel in e.get("relationships") or []:
            rel_name = _norm(rel.get("name"))
            if rel_name and rel_name != name:
                p["relationships"][rel_name] = rel.get("relation", "")
        for fact in e.get("key_facts") or []:
            p["key_facts"].add(str(fact))
        ch_no = e.get("chapter_no")
        if ch_no is not None:
            p["first_chapter"] = min(p["first_chapter"], ch_no) if p["first_chapter"] is not None else ch_no
            p["last_chapter"] = max(p["last_chapter"], ch_no) if p["last_chapter"] is not None else ch_no

    result: list[dict] = []
    for key in order:
        p = persons[key]
        result.append(
            {
                "name": p["name"],
                "aliases": sorted(p["aliases"]),
                "role": _pick_role(p["roles"]),
                "personality": "；".join(dict.fromkeys(p["personality"])),
                "speech_style": "；".join(dict.fromkeys(p["speech_style"])),
                "relationships": [{"name": k, "relation": v} for k, v in p["relationships"].items()],
                "key_facts": sorted(p["key_facts"]),
                "first_chapter": p["first_chapter"],
                "last_chapter": p["last_chapter"],
            }
        )
    return result


def upsert_character(novel, data: dict) -> Character | None:
    """写入角色卡；已审核或人工录入的角色不被覆盖。"""
    name = data.get("name")
    if not name:
        return None
    existing = Character.objects.filter(novel=novel, name=name).first()
    if existing and (existing.is_approved or existing.source == CharacterSource.MANUAL):
        return existing
    if existing is None:
        existing = Character(novel=novel, name=name, source=CharacterSource.AUTO)

    existing.aliases = data.get("aliases") or []
    existing.role = data.get("role") or "other"
    existing.personality = data.get("personality") or ""
    existing.speech_style = data.get("speech_style") or ""
    existing.relationships = data.get("relationships") or []
    existing.key_facts = data.get("key_facts") or []
    existing.first_chapter = data.get("first_chapter")
    existing.last_chapter = data.get("last_chapter")
    existing.is_approved = False
    existing.save()
    existing.refresh_persona()
    return existing


def extract_characters(novel, progress=None) -> list[dict]:
    chapters = io.load_jsonl(novel.text_dir / "chapters.jsonl")
    if not chapters:
        raise LLMError("尚未解析，请先执行解析")

    llm = get_llm()
    model = get_config()["llm"]["models"]["extract"]
    entries: list[dict] = []
    total = len(chapters)
    for i, ch in enumerate(chapters):
        for e in _extract_chapter(llm, model, ch):
            e["chapter_no"] = ch["no"]
            entries.append(e)
        if progress:
            progress(int(100 * (i + 1) / total), f"抽取角色 第 {i + 1}/{total} 章")

    merged = merge_entries(entries)
    for m in merged:
        upsert_character(novel, m)

    io.save_json(novel.meta_dir / "characters.json", merged)
    novel.meta["character_count"] = Character.objects.filter(novel=novel).count()
    novel.save(update_fields=["meta"])
    return merged
