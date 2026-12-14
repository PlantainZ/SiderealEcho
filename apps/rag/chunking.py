"""文本切分：按段落聚合、带重叠的字符级分块（对人类可读、可单测）。"""
from __future__ import annotations

import re


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """把一段文本切成约 chunk_size 字符的块，段落优先，块间保留 overlap 字符重叠。"""
    paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for para in paragraphs:
        if buf and len(buf) + len(para) + 1 > chunk_size:
            chunks.append(buf)
            tail = buf[-overlap:] if overlap > 0 else ""
            buf = tail
        buf = f"{buf}\n{para}".strip() if buf else para
    if buf.strip():
        chunks.append(buf.strip())
    return chunks


def build_chunks(chapters: list[dict], novel_id: str, chunk_size: int, overlap: int) -> list[dict]:
    """把章节列表切成带元数据的 chunk 记录列表。"""
    records: list[dict] = []
    for ch in chapters:
        for i, text in enumerate(chunk_text(ch["text"], chunk_size, overlap)):
            records.append(
                {
                    "id": f"{novel_id}-{ch['no']}-{i}",
                    "novel_id": str(novel_id),
                    "chapter_no": ch["no"],
                    "char_index": i,
                    "text": text,
                }
            )
    return records
