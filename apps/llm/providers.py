"""LLM / Embedding 提供方的抽象接口与具体实现。

所有实现都只在被实例化时才真正连接外部资源（懒加载），
因此 import 本模块不会触发网络请求或模型加载。
"""
from __future__ import annotations

import hashlib
import json
import math
from abc import ABC, abstractmethod
from typing import Any, Iterator

import httpx


class LLMError(RuntimeError):
    """LLM 相关错误，message 面向人类可读。"""


class LLMProvider(ABC):
    @abstractmethod
    def chat(self, messages: list[dict], model: str | None = None, temperature: float | None = None) -> str:
        """一次性补全，返回完整文本。"""

    @abstractmethod
    def chat_stream(self, messages: list[dict], model: str | None = None, temperature: float | None = None) -> Iterator[str]:
        """流式补全，逐个 token 产出。"""


class OpenAICompatLLM(LLMProvider):
    """OpenAI 兼容 /chat/completions 客户端。

    覆盖：Ollama(其 /v1 端点)、DeepSeek、OpenAI、vLLM 等。
    """

    def __init__(self, base_url: str, api_key: str = "", timeout: float = 180, max_retries: int = 2):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self._client = httpx.Client(base_url=self.base_url, timeout=self.timeout)

    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _payload(self, messages, model, temperature, stream):
        return {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }

    def chat(self, messages, model=None, temperature=None) -> str:
        payload = self._payload(messages, model, temperature, False)
        last_err: Exception | None = None
        for _ in range(self.max_retries + 1):
            try:
                resp = self._client.post("/chat/completions", json=payload, headers=self._headers())
                resp.raise_for_status()
                data = resp.json()
                return (data["choices"][0]["message"].get("content") or "").strip()
            except Exception as exc:  # noqa: BLE001 - 统一重试后抛出
                last_err = exc
        raise LLMError(f"LLM 调用失败（已重试 {self.max_retries} 次）：{last_err}")

    def chat_stream(self, messages, model=None, temperature=None) -> Iterator[str]:
        payload = self._payload(messages, model, temperature, True)
        try:
            with self._client.stream("POST", "/chat/completions", json=payload, headers=self._headers()) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    line = line.strip() if isinstance(line, str) else line.decode("utf-8").strip()
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    choices = chunk.get("choices") or []
                    if choices:
                        delta = choices[0].get("delta") or {}
                        piece = delta.get("content")
                        if piece:
                            yield piece
        except httpx.HTTPStatusError as exc:
            raise LLMError(f"LLM 流式调用失败：HTTP {exc.response.status_code} {exc.response.text[:500]}")
        except LLMError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"LLM 流式调用失败：{exc}")

    def ping(self, timeout: float = 5.0) -> bool:
        """轻量连通性检查：GET /models（不消耗生成额度）。"""
        try:
            resp = self._client.get("/models", timeout=timeout)
            return resp.status_code < 500
        except Exception:
            return False


class EmbeddingProvider(ABC):
    dimension: int

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """批量向量化，返回与 texts 等长的向量列表。"""

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


class OpenAICompatEmbedding(EmbeddingProvider):
    """OpenAI 兼容 /embeddings 客户端。"""

    def __init__(self, base_url: str, api_key: str, model: str, dimension: int, batch_size: int = 32, timeout: float = 180):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.dimension = dimension
        self.batch_size = batch_size
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            resp = self._client.post(
                "/embeddings",
                json={"model": self.model, "input": batch},
                headers=self._headers(),
            )
            resp.raise_for_status()
            data = resp.json()
            items = sorted(data.get("data", []), key=lambda d: d.get("index", 0))
            for item in items:
                vectors.append(item["embedding"])
        return vectors


class LocalSentenceTransformerEmbedding(EmbeddingProvider):
    """本地 sentence-transformers 加载模型（懒加载）。"""

    def __init__(self, model_name: str, dimension: int | None = None, batch_size: int = 32):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise LLMError(
                "未安装 sentence-transformers。请安装 requirements-optional.txt，"
                "或把 config.yaml 里 embedding.provider 改为 openai_compat / hashing。"
            ) from exc
        self.model_name = model_name
        self.batch_size = batch_size
        self._model = SentenceTransformer(model_name)
        self.dimension = dimension or int(self._model.get_sentence_embedding_dimension())

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, batch_size=self.batch_size, normalize_embeddings=True)
        return [list(map(float, vec)) for vec in vectors]


class HashingEmbedding(EmbeddingProvider):
    """确定性哈希伪向量：仅用于无真实模型时的测试/演示，无语义。"""

    def __init__(self, dimension: int = 64):
        self.dimension = dimension

    def _hash_vec(self, text: str) -> list[float]:
        values: list[float] = []
        counter = 0
        while len(values) < self.dimension:
            digest = hashlib.sha256(f"{counter}:{text}".encode("utf-8")).digest()
            values.extend(b for b in digest)
            counter += 1
        vec = [((v / 255.0) - 0.5) for v in values[: self.dimension]]
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_vec(t) for t in texts]


def build_llm(cfg: dict) -> LLMProvider:
    llm_cfg = cfg.get("llm", {})
    provider = llm_cfg.get("provider", "ollama")
    if provider in ("ollama", "openai_compat"):
        return OpenAICompatLLM(
            base_url=llm_cfg.get("base_url", "http://127.0.0.1:11434/v1"),
            api_key=llm_cfg.get("api_key", ""),
            timeout=float(llm_cfg.get("timeout_seconds", 180)),
            max_retries=int(llm_cfg.get("max_retries", 2)),
        )
    raise LLMError(f"未知 llm.provider: {provider!r}（可选 ollama / openai_compat）")


def build_embedding(cfg: dict) -> EmbeddingProvider:
    emb_cfg = cfg.get("embedding", {})
    llm_cfg = cfg.get("llm", {})
    provider = emb_cfg.get("provider", "local")
    if provider == "local":
        return LocalSentenceTransformerEmbedding(
            model_name=emb_cfg.get("model", "BAAI/bge-m3"),
            dimension=emb_cfg.get("dimension"),
            batch_size=int(emb_cfg.get("batch_size", 32)),
        )
    if provider == "openai_compat":
        base_url = emb_cfg.get("base_url") or llm_cfg.get("base_url", "")
        api_key = emb_cfg.get("api_key") or llm_cfg.get("api_key", "")
        return OpenAICompatEmbedding(
            base_url=base_url,
            api_key=api_key,
            model=emb_cfg.get("model", "text-embedding-3-small"),
            dimension=int(emb_cfg.get("dimension", 1024)),
            batch_size=int(emb_cfg.get("batch_size", 32)),
        )
    if provider == "hashing":
        return HashingEmbedding(dimension=int(emb_cfg.get("dimension") or 64))
    raise LLMError(f"未知 embedding.provider: {provider!r}（可选 local / openai_compat / hashing）")
