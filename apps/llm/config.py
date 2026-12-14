"""本地配置加载。

加载顺序：config.yaml -> （缺失则复制）config.example.yaml -> 内置 DEFAULTS。
再用环境变量覆盖（前缀 SIDEREAL_，路径中的 . 换成 _，例如 SIDEREAL_LLM_PROVIDER）。

返回的是普通嵌套 dict，便于人类直接阅读；业务代码用 get_config() 取。
"""
from __future__ import annotations

import copy
import os
import shutil
from pathlib import Path
from typing import Any

import yaml

# 与 config.example.yaml 完全对齐的兜底默认值（防止配置文件缺字段时崩溃）。
DEFAULTS: dict[str, Any] = {
    "llm": {
        "provider": "ollama",
        "base_url": "http://127.0.0.1:11434/v1",
        "api_key": "",
        "models": {
            "chat": "qwen2.5:14b-instruct",
            "extract": "qwen2.5:14b-instruct",
            "summarize": "qwen2.5:14b-instruct",
        },
        "temperature": 0.7,
        "timeout_seconds": 180,
        "max_retries": 2,
    },
    "embedding": {
        "provider": "local",
        "model": "BAAI/bge-m3",
        "base_url": "",
        "api_key": "",
        "dimension": 1024,
        "batch_size": 32,
    },
    "rag": {
        "vector_store": "numpy",
        "chunk_size": 800,
        "chunk_overlap": 100,
        "top_k": 8,
        "context_budget_tokens": 4000,
    },
    "storage": {"data_dir": "data"},
    "server": {"cors_origins": ["http://127.0.0.1:5173", "http://localhost:5173"]},
}


def _deep_merge(base: dict, override: dict | None) -> dict:
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _apply_env_overrides(cfg: dict) -> dict:
    """按 SIDEREAL_ 前缀用环境变量覆盖少量常用配置项。"""

    def _set(path: list[str], key: str) -> None:
        env_key = "SIDEREAL_" + "_".join(path + [key]).upper()
        value = os.environ.get(env_key)
        if value:
            node: dict = cfg
            for part in path:
                node = node.setdefault(part, {})
            node[key] = value

    _set([], "data_dir")
    _set(["llm"], "provider")
    _set(["llm"], "base_url")
    _set(["llm"], "api_key")
    _set(["llm", "models"], "chat")
    _set(["llm", "models"], "extract")
    _set(["llm", "models"], "summarize")
    _set(["embedding"], "provider")
    _set(["embedding"], "model")
    _set(["embedding"], "base_url")
    _set(["embedding"], "api_key")
    _set(["rag"], "vector_store")
    return cfg


_CONFIG: dict | None = None
_PROJECT_ROOT: Path | None = None


def project_root() -> Path:
    """项目根目录（apps/llm/config.py 的上三级）。"""
    return Path(__file__).resolve().parent.parent.parent


def load_config(base_dir: Path | str | None = None) -> dict:
    """加载并缓存配置。可重复调用，结果缓存于模块级。"""
    global _CONFIG
    if _CONFIG is not None:
        return _CONFIG

    base = Path(base_dir) if base_dir else project_root()
    cfg_path = base / "config.yaml"
    example_path = base / "config.example.yaml"

    if not cfg_path.exists() and example_path.exists():
        shutil.copyfile(example_path, cfg_path)

    data: dict = {}
    if cfg_path.exists():
        data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}

    cfg = _deep_merge(DEFAULTS, data)
    cfg = _apply_env_overrides(cfg)

    # storage.data_dir 统一解析为绝对路径，避免各模块各自拼路径出错。
    data_dir = Path(cfg["storage"]["data_dir"])
    if not data_dir.is_absolute():
        data_dir = base / data_dir
    cfg["storage"]["data_dir_abs"] = str(data_dir)

    _CONFIG = cfg
    return cfg


def get_config() -> dict:
    """获取配置；尚未加载时先加载。"""
    if _CONFIG is None:
        load_config()
    return _CONFIG
