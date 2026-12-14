"""检索：query -> 余弦相似度排序，支持按角色名/别名做相关性前置（保证"角色已知"）。"""
from __future__ import annotations

import numpy as np

from apps.llm import LLMError, get_config, get_embedding
from .vectorstore import NumpyVectorStore


def retrieve(novel, query: str, character=None, top_k: int | None = None) -> list[dict]:
    """在小说索引中检索与 query 最相关的 chunk。

    返回 [{'id','chapter_no','char_index','text','score'}]。
    若给定 character，则命中共 name/aliases 的 chunk 排前，其余剧情 chunk 补足。
    """
    store = NumpyVectorStore(novel.index_dir)
    if not store.exists():
        raise LLMError("尚未建立向量索引，请先完成嵌入")

    records, vectors = store.load()
    if len(records) == 0:
        return []

    embedding = get_embedding()
    qvec = np.asarray(embedding.embed_one(query), dtype="float32")
    qnorm = float(np.linalg.norm(qvec))
    qvec = qvec / (qnorm if qnorm > 0 else 1.0)
    vec_norm = np.linalg.norm(vectors, axis=1, keepdims=True)
    vec_norm = np.where(vec_norm == 0, 1.0, vec_norm)
    vectors = vectors / vec_norm
    scores = vectors @ qvec

    top_k = top_k or int(get_config()["rag"]["top_k"])
    order = np.argsort(-scores)

    if character is not None:
        names = [character.name] + list(character.aliases or [])
        candidates = order[: top_k * 4]
        mentioned = [int(i) for i in candidates if any(n and n in records[int(i)]["text"] for n in names)]
        others = [int(i) for i in candidates if i not in mentioned]
        ordered = mentioned + others
    else:
        ordered = [int(i) for i in order]

    results: list[dict] = []
    for idx in ordered:
        if len(results) >= top_k:
            break
        record = records[idx]
        results.append(
            {
                "id": record["id"],
                "chapter_no": record["chapter_no"],
                "char_index": record.get("char_index"),
                "text": record["text"],
                "score": round(float(scores[idx]), 4),
            }
        )
    return results
