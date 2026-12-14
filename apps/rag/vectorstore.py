"""内置向量库（NumpyVectorStore）：透明、无重依赖、单机可审计。

- vectors.npy：n x dim 的 float32 向量矩阵
- meta.json  ：与向量逐行对齐的 chunk 记录（id/chapter_no/char_index/text）

单用户本地规模（几千~几万 chunk）下，内存加载 + numpy 余弦检索足够快。
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np


class NumpyVectorStore:
    def __init__(self, dir_path: str | Path):
        self.dir = Path(dir_path)

    @property
    def vectors_path(self) -> Path:
        return self.dir / "vectors.npy"

    @property
    def meta_path(self) -> Path:
        return self.dir / "meta.json"

    def exists(self) -> bool:
        return self.vectors_path.exists() and self.meta_path.exists()

    def save(self, records: list[dict], vectors: list[list[float]]) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        arr = np.asarray(vectors, dtype="float32")
        np.save(self.vectors_path, arr)
        self.meta_path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")

    def load(self) -> tuple[list[dict], np.ndarray]:
        vectors = np.load(self.vectors_path)
        records = json.loads(self.meta_path.read_text(encoding="utf-8"))
        return records, vectors
