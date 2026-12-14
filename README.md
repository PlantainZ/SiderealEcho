# SiderealEcho · 电子书角色扮演 RAG 网站

本地优先的单用户网站：上传电子书（PDF / DOCX / TXT）→ 自动解析、切分、向量化，形成「个人 RAG 私域」→ 自动抽取角色（LLM 抽取 + 人工审核）→ 选择角色进行**不 OOC** 的流式角色扮演对话。小说原文与对话全部落盘本地，不上云；全流程数据格式清晰，可直接导出微调数据集（ShareGPT / Alpaca / ChatML）。

## 当前已有功能
- 上传小说 → 后台管线自动：解析 → 章节切分 → 分块 → 嵌入索引 → 章节摘要 → 角色抽取
- 角色卡人工审核 / 编辑 / 新增；角色设定渲染为系统提示词（反 OOC 守则）
- 选择角色对话：检索相关剧情（按角色相关性前置）+ 流式输出 + 引用来源 + 赞/踩质量门
- 本地存储：`data/<novel_id>/`（原文、文本、分块、向量、摘要、角色、对话日志）
- 微调数据导出：ShareGPT / Alpaca / ChatML / 角色卡

## 正在修缮 _v0.1
- 将sqlite替换成postgreSQL，所有文档用pg本地存储。
- Readme修缮

## 技术栈
- 后端：Django 6.1 + DRF，SQLite，SSE 流式
- RAG：本地 sentence-transformers（默认 bge-m3，可切 API embedding），内置透明 NumpyVectorStore
- LLM：本地优先（Ollama 的 OpenAI 兼容端点），可配 DeepSeek / OpenAI / vLLM
- 前端：React + Vite + TypeScript

## 快速开始
```bash
# 0) 环境：Python 3.12+；本地 LLM 可选 Ollama（https://ollama.com）
# 1) 后端依赖
python -m venv .venv
.venv\Scripts\python -m pip install --no-cache-dir -r requirements.txt
# 可选：本地 embedding 需要
.venv\Scripts\python -m pip install --no-cache-dir -r requirements-optional.txt

# 2) 配置（复制示例后按需修改）
copy config.example.yaml config.yaml      # 默认 Ollama + 本地 bge-m3

# 3) 建库 + 启动
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py run_worker    # 终端 1：后台任务 worker
.venv\Scripts\python manage.py runserver     # 终端 2：API（127.0.0.1:8000）

# 4) 前端
cd frontend
pnpm install      # 或 npm install
pnpm dev          # http://127.0.0.1:5173（已代理 /api 到 8000）
```

## 测试
```bash
.venv\Scripts\python manage.py test
```
测试用哈希伪向量，无需真实模型/网络。

## 文档
- [docs/architecture.md](docs/architecture.md) —— 架构、模块职责、数据流
- [docs/data-formats.md](docs/data-formats.md) —— 各中间产物与导出格式的字段 schema
- [docs/finetune.md](docs/finetune.md) —— 微调数据管线与 LoRA/QLoRA 指引
