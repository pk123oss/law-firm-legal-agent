# 律所法律服务智能体 — 本地知识库与数据目录

## 目录结构

- `data/sft/`：大模型微调与评测数据集（Alpaca / LLaMA-Factory 格式）
  - `legal_sft_train.jsonl` / `legal_sft_val.jsonl`：训练与验证集
  - `dataset_info.json`：LLaMA-Factory 数据集注册文件
  - `by_task/`：按任务类型拆分的独立子集（`rag_qa.jsonl`、`contract_risk_json.jsonl`、`contract_rewrite.jsonl`、`legal_document.jsonl`）
- `data/knowledge_base/`：本地 RAG 知识库与业务模板库
  - `laws/`：核心法律法规与司法解释原文（按法条结构化，供 RAG 切分与溯源）
  - `contracts/`：标准合同模板与《常见合同风险条款审查清单.json》（供 LangGraph 风险比对节点使用）
  - `documents/`：12 类高频法律文书标准模板及【所需文件/证据材料清单】
  - `cases/`：高频民事典型案例库（供 RAG 相似案例推送与律师类案检索使用）
