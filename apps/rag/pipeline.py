"""处理管线：解析 -> 切分 -> 嵌入索引 -> 章节摘要 -> 角色抽取。

每个步骤都是独立函数 run_*，可由 worker 按 Task.kind 单独调用，
也可由 run_full_pipeline 串联执行并映射整体进度 0-100。
"""
from __future__ import annotations

from apps.library.models import Novel, NovelStatus
from apps.llm import LLMError, extract_json, get_config, get_embedding, get_llm
from . import io
from .chunking import build_chunks
from .models import ChapterSummary
from .parsers import detect_chapters, parse_file
from .vectorstore import NumpyVectorStore


def run_parse(novel: Novel, progress=None) -> None:
    novel.ensure_dirs()
    novel.status = NovelStatus.PARSING
    novel.save(update_fields=["status"])
    if progress:
        progress(5, "读取原始文件")
    raw = parse_file(novel)
    if progress:
        progress(35, "检测章节结构")
    chapters = detect_chapters(raw)
    (novel.text_dir / "full.txt").write_text(raw, encoding="utf-8")
    io.save_jsonl(novel.text_dir / "chapters.jsonl", chapters)
    novel.meta["chapter_count"] = len(chapters)
    novel.save(update_fields=["meta"])
    if progress:
        progress(100, f"解析完成，共 {len(chapters)} 章")


def run_chunk(novel: Novel, progress=None) -> None:
    chapters = io.load_jsonl(novel.text_dir / "chapters.jsonl")
    if not chapters:
        raise LLMError("尚未解析，请先执行解析")
    novel.status = NovelStatus.CHUNKING
    novel.save(update_fields=["status"])
    rag_cfg = get_config()["rag"]
    records = build_chunks(chapters, str(novel.id), int(rag_cfg["chunk_size"]), int(rag_cfg["chunk_overlap"]))
    io.save_jsonl(novel.chunks_dir / "chunks.jsonl", records)
    novel.meta["chunk_count"] = len(records)
    novel.save(update_fields=["meta"])
    if progress:
        progress(100, f"切分完成，共 {len(records)} 块")


def run_embed(novel: Novel, progress=None) -> None:
    records = io.load_jsonl(novel.chunks_dir / "chunks.jsonl")
    if not records:
        raise LLMError("尚未切分，请先执行切分")
    novel.status = NovelStatus.EMBEDDING
    novel.save(update_fields=["status"])

    embedding = get_embedding()
    batch_size = int(get_config()["embedding"].get("batch_size", 32))
    texts = [r["text"] for r in records]
    vectors: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        vectors.extend(embedding.embed(batch))
        if progress:
            done = min(start + batch_size, len(texts))
            progress(int(100 * done / len(texts)), f"嵌入 {done}/{len(texts)}")

    store = NumpyVectorStore(novel.index_dir)
    store.save(records, vectors)
    novel.meta["vector_count"] = len(records)
    novel.save(update_fields=["meta"])
    if progress:
        progress(100, "嵌入与索引完成")


_SUMMARY_SYSTEM = "你是小说章节整理助手。请用简洁准确的中文总结小说章节，只输出 JSON，不要输出其他文字。"


def _summarize_chapter(llm, model: str, chapter: dict) -> tuple[str, list[str]]:
    text = chapter["text"][:6000]
    user = (
        "请总结以下小说章节，输出 JSON：{\"summary\": \"2-3句中文摘要\", \"key_events\": [\"关键事件1\", \"关键事件2\"]}\n\n"
        f"章节标题：{chapter['title']}\n\n章节内容：\n{text}"
    )
    raw = llm.chat(
        [{"role": "system", "content": _SUMMARY_SYSTEM}, {"role": "user", "content": user}],
        model=model,
        temperature=0.3,
    )
    data = extract_json(raw)
    if not isinstance(data, dict):
        data = {"summary": raw[:300], "key_events": []}
    return data.get("summary", "") or "", data.get("key_events") or []


def run_summarize(novel: Novel, progress=None) -> None:
    chapters = io.load_jsonl(novel.text_dir / "chapters.jsonl")
    if not chapters:
        raise LLMError("尚未解析，请先执行解析")
    novel.status = NovelStatus.EXTRACTING
    novel.save(update_fields=["status"])

    llm = get_llm()
    model = get_config()["llm"]["models"]["summarize"]
    ChapterSummary.objects.filter(novel=novel).delete()
    summaries: list[dict] = []
    total = len(chapters)
    for i, ch in enumerate(chapters):
        summary, key_events = _summarize_chapter(llm, model, ch)
        ChapterSummary.objects.create(
            novel=novel, chapter_no=ch["no"], title=ch["title"], summary=summary, key_events=key_events
        )
        summaries.append({"no": ch["no"], "title": ch["title"], "summary": summary, "key_events": key_events})
        if progress:
            progress(int(100 * (i + 1) / total), f"摘要第 {i + 1}/{total} 章")
    io.save_json(novel.meta_dir / "summaries.json", summaries)
    novel.meta["summary_count"] = len(summaries)
    novel.save(update_fields=["meta"])


def run_extract(novel: Novel, progress=None) -> None:
    novel.status = NovelStatus.EXTRACTING
    novel.save(update_fields=["status"])
    # 角色抽取逻辑放在 characters 应用，避免引擎反向依赖
    from apps.characters.extraction import extract_characters

    extract_characters(novel, progress)


def run_full_pipeline(novel: Novel, progress=None) -> None:
    steps = [
        (run_parse, 0, 20),
        (run_chunk, 20, 45),
        (run_embed, 45, 70),
        (run_summarize, 70, 85),
        (run_extract, 85, 100),
    ]
    for fn, start, end in steps:

        def sub_progress(pct: int, msg: str, _start=start, _end=end) -> None:
            overall = _start + (_end - _start) * (pct / 100.0)
            if progress:
                progress(int(overall), msg)

        fn(novel, sub_progress)
