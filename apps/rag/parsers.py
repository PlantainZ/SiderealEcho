"""文档解析：PDF / DOCX / TXT -> 纯文本，并做章节检测。

每种格式一个独立函数，输出统一为章节化文本；扫描 PDF 给出明确报错。
"""
from __future__ import annotations

import re
from pathlib import Path

import charset_normalizer

from apps.llm import LLMError

# 章节标题正则：中文「第X章/回/节/卷/部/集/篇」、英文 Chapter、序章/楔子/尾声/番外等。
CHAPTER_HEADING_RE = re.compile(
    r"^\s*(?:第\s*[0-9零一二三四五六七八九十百千万两]+\s*[章回节卷部集篇]|"
    r"(?:Chapter|CHAPTER)\s+\d+|序章|楔子|尾声|后记|番外)\s*[:：.、\s]?\s*(.*)$"
)


def parse_txt(path: Path) -> str:
    best = charset_normalizer.from_path(str(path)).best()
    if best is None:
        return path.read_text(encoding="utf-8", errors="replace")
    return str(best)


def parse_docx(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    parts = [p.text for p in document.paragraphs if p.text.strip()]
    return "\n".join(parts)


def parse_pdf(path: Path) -> str:
    try:
        import pymupdf
    except ImportError as exc:
        raise LLMError("未安装 PyMuPDF，无法解析 PDF（pip install pymupdf）") from exc

    document = pymupdf.open(str(path))
    pages = [page.get_text("text") for page in document]
    text = "\n".join(pages)
    if not text.strip():
        raise LLMError("该 PDF 无文本层（可能是扫描件），请先 OCR，或改用 TXT/DOCX 格式")
    return text


def parse_file(novel) -> str:
    """按 novel.file_format 解析其原始文件为纯文本。"""
    files = [f for f in novel.source_dir.iterdir() if f.is_file()]
    if not files:
        raise LLMError("未找到原始文件，请重新上传")
    path = files[0]
    if novel.file_format == "txt":
        return parse_txt(path)
    if novel.file_format == "docx":
        return parse_docx(path)
    if novel.file_format == "pdf":
        return parse_pdf(path)
    raise LLMError(f"不支持的格式: {novel.file_format}")


def detect_chapters(raw_text: str) -> list[dict]:
    """把全文按章节标题切分为 [{'no': 序号, 'title': 标题行, 'text': 正文}]。

    检测不到章节时退化为单章「全文」。
    """
    lines = raw_text.splitlines()
    headings: list[tuple[int, str]] = []
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if len(stripped) > 60:
            continue
        if CHAPTER_HEADING_RE.match(stripped):
            headings.append((idx, stripped))

    if len(headings) < 2:
        return [{"no": 1, "title": "全文", "text": raw_text.strip()}]

    chapters: list[dict] = []
    for i, (start, title) in enumerate(headings):
        end = headings[i + 1][0] if i + 1 < len(headings) else len(lines)
        body = "\n".join(lines[start + 1 : end]).strip()
        chapters.append({"no": i + 1, "title": title, "text": body})
    return chapters
