"""LLM / Embedding 提供方抽象层。

这是全项目调用模型与向量化的唯一入口：业务代码只 import 本包，
不直接接触 httpx / sentence-transformers / 各家 SDK。
"""
from .config import get_config, load_config
from .providers import (
    EmbeddingProvider,
    HashingEmbedding,
    LLMError,
    LLMProvider,
    LocalSentenceTransformerEmbedding,
    OpenAICompatEmbedding,
    OpenAICompatLLM,
    build_embedding,
    build_llm,
)
from .utils import extract_json
from .client import get_embedding, get_llm, reset_providers

__all__ = [
    "get_config",
    "load_config",
    "get_llm",
    "get_embedding",
    "reset_providers",
    "build_llm",
    "build_embedding",
    "LLMProvider",
    "EmbeddingProvider",
    "LLMError",
    "extract_json",
    "OpenAICompatLLM",
    "OpenAICompatEmbedding",
    "LocalSentenceTransformerEmbedding",
    "HashingEmbedding",
]
