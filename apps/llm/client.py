"""懒加载的全局 provider 单例。

业务代码用 get_llm() / get_embedding() 获取，首次调用才真正实例化（连接/加载模型）。
"""
from __future__ import annotations

from .config import get_config
from .providers import LLMProvider, EmbeddingProvider, build_llm, build_embedding

_llm: LLMProvider | None = None
_embedding: EmbeddingProvider | None = None


def get_llm() -> LLMProvider:
    global _llm
    if _llm is None:
        _llm = build_llm(get_config())
    return _llm


def get_embedding() -> EmbeddingProvider:
    global _embedding
    if _embedding is None:
        _embedding = build_embedding(get_config())
    return _embedding


def reset_providers() -> None:
    """清空缓存（配置变更后调用，便于测试）。"""
    global _llm, _embedding
    _llm = None
    _embedding = None
