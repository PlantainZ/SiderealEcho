# 微调数据管线与指引

## 目标
产出可直接用于 LoRA/QLoRA 的角色扮演微调数据：稳定的系统提示词（角色卡 + 反 OOC 守则）+ 多轮对话。

## 数据来源（均为本地）
1. **对话**：`data/<novel_id>/conversations/<conv_id>.jsonl`（原始日志，DB 为准）
2. **角色卡**：DB `Character.persona_text`（人工审核后的渲染版），导出为 `characters` 格式
3. **章节摘要**：`ChapterSummary`，可用作剧情背景素材

## 推荐工作流
1. 完成角色审核（保证 persona 质量）。
2. 与角色进行多轮高质量对话，对好回复点 👍、差回复点 👎。
3. 导出：`GET /api/novels/{id}/export/?fmt=sharegpt&quality=up`（只取「已赞且无踩」会话）。
4. 人工抽查导出的 JSONL，必要时删除低质条目。
5. 喂给训练框架。

## 格式 → 训练框架映射
| 格式 | 适用框架 |
|---|---|
| sharegpt | LLaMA-Factory（`--dataset` 直接用）、Axolotl（sharegpt 格式） |
| alpaca | 多数通用 SFT 框架 |
| chatml | Axolotl / 原生 ChatML 模板模型 |

示例（LLaMA-Factory）：
```bash
# 把导出的 sharegpt jsonl 放入 LLaMA-Factory/data/ 并注册到 dataset_info.json
llamafactory-cli train \
  --stage sft --do_train --model_name_or_path Qwen/Qwen2.5-7B-Instruct \
  --dataset your_sharegpt_dataset --template qwen --finetuning_type lora \
  --lora_target all --output_dir output/roleplay
```

## 角色一致性（反 OOC）调优要点
- 系统提示词务必稳定：同一角色的 persona 文本在训练数据中应一致，否则模型学不到稳定人格。
- 训练数据里保留「被问书外问题 → 角色委婉拒绝」的样例，可强化 OOC 防护。
- 若需更强 OOC 约束，可在推理阶段加一层生成后 OOC 打分（当前未实现，见 docs/architecture.md「反 OOC 三层」第 3 层）。

## 可解释性约定
- 所有导出为纯函数（`apps/finetune/exporters.py`），逐字段可审计。
- 原始日志保留 `sources`（检索来源）与 `rating`，便于回溯「某句回复依据了哪段剧情」。
