# 数据格式说明

所有中间产物与导出均为 UTF-8 文本，可直接用编辑器/`jq` 检查。

## 本地目录 `data/<novel_id>/`
```
source/              原始上传文件（原样保留）
text/
  full.txt           解析后的全文
  chapters.jsonl     章节列表，每行：{"no":1,"title":"第一章 相遇","text":"..."}
chunks/
  chunks.jsonl       分块，每行：{"id":"<novel>-1-0","novel_id":"...","chapter_no":1,"char_index":0,"text":"..."}
index/
  vectors.npy        n×dim float32 向量矩阵（与 meta.json 逐行对齐）
  meta.json          [{"id","chapter_no","char_index","text"}, ...]
meta/
  summaries.json     章节摘要：[{"no":1,"title":"...","summary":"...","key_events":["..."]}]
  characters.json    角色卡（抽取结果）：[{name,aliases,role,personality,speech_style,relationships,key_facts,first_chapter,last_chapter}]
conversations/
  <conv_id>.jsonl    单行完整会话快照（见下）
```

## 对话日志 `conversations/<conv_id>.jsonl`
```json
{
  "version": 1,
  "ts": "2026-12-04T23:00:00+08:00",
  "novel_id": "...",
  "character_id": "...",
  "character_name": "林晚风",
  "system": "<角色卡 + 反OOC守则>",
  "messages": [
    {"role":"user","content":"...","sources":[],"rating":null},
    {"role":"assistant","content":"...","sources":[{"id":"...","chapter_no":1,"char_index":0,"text":"...","score":0.8}],"rating":"up"}
  ]
}
```

## 微调导出（GET /api/novels/{id}/export/?fmt=...&quality=...）

### ShareGPT（fmt=sharegpt，.jsonl，多轮，推荐）
```json
{"conversations":[{"from":"system","value":"<系统提示词>"},{"from":"human","value":"<用户>"},{"from":"gpt","value":"<助手>"}]}
```

### Alpaca（fmt=alpaca，.jsonl，单轮）
每条 = 一个（用户→助手）相邻对：
```json
{"instruction":"<系统提示词>","input":"<用户消息>","output":"<助手回复>"}
```

### ChatML（fmt=chatml，.txt，多轮 token 序列）
```
<|im_start|>system
<系统提示词><|im_end|>
<|im_start|>user
<用户><|im_end|>
<|im_start|>assistant
<助手><|im_end|>
```

### 角色卡（fmt=characters，.jsonl）
```json
{"name":"林晚风","aliases":["林"],"role":"protagonist","persona":"<渲染后的角色设定>"}
```

## 质量门（quality 参数）
- `quality=all`（默认）：导出全部对话
- `quality=up`：仅保留「至少一条助手消息被赞、且无被踩」的会话
- 赞/踩在前端对话页对助手消息点 👍/👎，写回 Message.rating
