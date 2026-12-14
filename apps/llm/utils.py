"""LLM 输出处理工具。"""
from __future__ import annotations

import json
import re


def extract_json(text: str):
    """从 LLM 输出中稳健提取 JSON 对象/数组。

    容忍 ```json 代码块、前后缀说明文字、以及模型自行添加的逗号尾随等轻微瑕疵。
    解析失败返回 None。
    """
    if not text:
        return None
    t = text.strip()

    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()

    try:
        return json.loads(t)
    except Exception:
        pass

    for opener, closer in (("[", "]"), ("{", "}")):
        start = t.find(opener)
        while start != -1:
            depth = 0
            for i in range(start, len(t)):
                if t[i] == opener:
                    depth += 1
                elif t[i] == closer:
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(t[start : i + 1])
                        except Exception:
                            break
            start = t.find(opener, start + 1)
    return None
