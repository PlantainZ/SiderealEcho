# 架构说明

## 设计原则
1. **本地优先**：小说原文、解析文本、向量、对话日志全部落盘本地；LLM 默认走本地 Ollama，但 Provider 抽象允许切 API。
2. **透明可审计**：中间产物都是人类可读的 JSON/JSONL/纯文本；向量库为自实现 NumpyVectorStore（`vectors.npy` + `meta.json`），无黑盒。
3. **接口隔离**：业务代码只 import `apps.llm`（模型/embedding 唯一入口）；检索通过 `apps.rag.retrieval`；数据格式统一在 `apps.rag.io` 与 `apps.finetune.exporters`。

## 目录结构
```
apps/
  llm/          Provider 抽象 + 配置加载 + JSON 提取工具（无 models）
  library/      Novel、Task 模型；上传/列表/删除 API；任务分发与 worker
  rag/          解析器、切分、向量库、检索、处理管线；ChapterSummary 模型
  characters/   Character 模型；LLM 抽取聚合；persona 渲染；审核 API
  chat/         Conversation/Message 模型；prompt 构建；SSE 流式；评分
  finetune/     对话日志落盘；ShareGPT/Alpaca/ChatML/角色卡导出
frontend/       React SPA（Vite）
data/           <novel_id>/ 本地数据（gitignore）
```

## 数据流
```
上传 -> source/ -> 解析(章节化) -> text/ -> 切分 -> chunks/
  -> 嵌入 -> index/(numpy)                 ┐
  -> 章节摘要(LLM) -> ChapterSummary        ├─(角色卡 + 剧情上下文)
  -> 角色抽取(LLM) -> Character(人工审核)   ┘
对话: 用户消息 -> 检索(按角色+剧情) -> prompt(角色卡+守则+上下文+历史)
      -> LLM 流式 -> SSE -> 落库 + conversations/<conv>.jsonl
导出: DB(Message/Conversation/Character) -> sharegpt/alpaca/chatml/characters
```

## 处理管线（apps/rag/pipeline.py）
`run_full_pipeline` 依次调用 `run_parse` → `run_chunk` → `run_embed` → `run_summarize` → `run_extract`，
每个 `run_*` 也可被 worker 按 `Task.kind` 单独执行。进度通过 `progress(pct, msg)` 回调回写 Task 与 Novel。

## 任务队列（无 Redis）
`Task` 表记录任务（pending/running/done/failed + progress）。
`python manage.py run_worker` 单进程轮询 pending 任务并执行（本地单用户足够）。
前端轮询 `GET /api/novels/{id}/tasks/` 展示进度。

## 反 OOC 三层
1. 固定 persona + 守则系统提示词（对话创建时冻结快照，改角色卡不影响进行中的对话）。
2. 检索只喂「该角色相关 + 剧情」片段（按 name/aliases 命中前置）。
3. （可选，未实现）生成后 OOC 打分重生成——见 docs/finetune.md 调优要点。

## 配置（config.yaml）
`apps/llm/config.py` 加载顺序：config.yaml →（缺失则复制）config.example.yaml → 内置默认 → 环境变量（`SIDEREAL_` 前缀）。
Provider 选择：
- llm.provider: `ollama`（默认，OpenAI 兼容 /v1）| `openai_compat`
- embedding.provider: `local`（sentence-transformers）| `openai_compat` | `hashing`（测试用伪向量）
- rag.vector_store: `numpy`（内置，默认）| 预留 `chroma`

## 关键设计决策
- **内置 NumpyVectorStore 而非 ChromaDB 作为默认**：单用户本地规模（几千~几万 chunk）下内存余弦检索足够快；且 `vectors.npy`+`meta.json` 完全透明、零重依赖（ChromaDB 会拖入 onnxruntime/grpcio/fastapi 等）。ChromaDB 保留为可选后端。
- **DB 为关系真相，文件为重物/产物**：角色卡、摘要、消息以 ORM 为准；`data/<id>/meta/*.json` 为可读导出快照。
- **手动/已审核角色不被再抽取覆盖**：`extraction.upsert_character` 只更新 `source=auto` 且未审核的角色。
