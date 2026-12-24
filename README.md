# ⚖️ 律所法律服务智能体系统（Law Firm Legal Service Agent）

> **96GB 算力蒸馏微调 → 8GB 显存端侧私有化部署 ｜ RAG 法条溯源 × LangGraph 合同审查状态图 × 三端人机协同**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1C3C3C)](https://github.com/langchain-ai/langgraph)
[![Ollama](https://img.shields.io/badge/Ollama-Local%20GGUF%20Q4__K__M-000000)](https://ollama.com/)

---

## 🎯 项目背景与核心痛点

中小型律所日常面临大量重复性法律咨询（劳动纠纷、婚姻家事、民间借贷等）与合同初审工作，同时受《数据安全法》《个人信息保护法》严格规制，**敏感案件数据严禁上云**，且中小律所本地硬件预算有限（常见仅 **8GB 显存**）。

本项目针对上述痛点，设计并实现了一套**“96GB 服务器蒸馏微调 + 4-bit 量化 + 8GB 端侧全本地闭环运行”**的律所法律服务智能体系统：
- **敏感数据不出所**：推理（Ollama）、向量检索（本地离线中文向量库）、业务数据（SQLite / MySQL）100% 本地运行。
- **人机协同闭环**：`客户咨询端` → `AI 初审（LangGraph）` → `律师工作台复核定稿（留痕版本对比）` → `管理后台监控抽检与知识库迭代`。

---

## 🏗️ 系统架构

```mermaid
flowchart TB
    subgraph FE["前端交互层 · Vue 3 + Element Plus"]
        C["客户咨询端<br/>RAG咨询 / 合同初审 / 文书生成"]
        L["律师工作台<br/>待办复核 / 留痕对比 / 数据看板"]
        A["管理后台<br/>知识库版本 / Agent监控抽检 / 风控"]
    end

    subgraph BE["后端服务层 · FastAPI + SQLAlchemy + JWT RBAC"]
        API["RESTful API 网关"]
        LG["LangGraph 合同审查状态图<br/>条款提取 → 风险识别 → 条件路由 → 修改建议 → 初审报告"]
        RAG["本地法律 RAG 引擎<br/>按【第X条】结构化切分 + 向量/关键词混合检索"]
    end

    subgraph AI["AI 模型层 · Ollama 私有化（8GB 显存流畅运行）"]
        M["专有法律模型（4.4GB GGUF Q4_K_M）<br/>7B-LoRA-v4 / Distill-32B→7B-v2"]
        KB["本地知识库（data/knowledge_base）<br/>法条原文 / 风险规则JSON / 12类文书与材料清单 / 典型案例"]
    end

    C & L & A --> API
    API --> LG & RAG
    LG & RAG --> M & KB
```

---

## 🔬 模型迭代与 8 模型全维度消融实验

为了在 **8GB 显存**约束下让 7B 模型达到最佳法律专业度与结构化输出能力，我们在 **96GB RTX PRO 6000 Blackwell** 服务器上构建了 **1,008 条**多领域法律微调数据集（覆盖 12 类民商事领域），并经历了 **4 版 LoRA 调优** 与 **2 版 32B→7B 白盒知识蒸馏**：

### 迭代演进思路
1. **LoRA v1 → v2**：扩大秩容量（`r=16 → 32`）并微调学习率，验证集 `Val Loss` 从 `0.6341` 降至 `0.6279`。
2. **LoRA v3（发现过拟合）**：引入 `rsLoRA (r=64, alpha=128)` 并将训练轮次拉长至 5 轮，虽第 2 轮即达 `0.5425`，但第 3~5 轮出现明显过拟合（最终 `Val Loss` 反弹至 `0.8811`）。
3. **LoRA v4（最优 LoRA 版）**：结合 v3 规律精准收敛至 **2 Epochs**，加强正则化（`dropout=0.15, weight_decay=0.08, lr=5e-5`），取得全场最低 `Val Loss = 0.5942`（`PPL = 1.81`）与最高吞吐 `83.7 tokens/s`。
4. **32B → 7B 白盒蒸馏 v1 → v2**：利用同源词表 `Qwen2.5-32B-Instruct`（4-bit NF4）作为教师模型计算 Logits KL 散度；v2 结合 `rsLoRA r=64` 与 `α=0.35`，取得全场最高**法条引用召回率 `45.1%`**（反超未微调 32B 与 7B 基座近一倍）。

### 8 模型对比评测结果（101 条留出验证集）

| 模型名称 | `Val Loss` ↓ | `PPL` ↓ | `法条引用召回 (%)` ↑ | `ROUGE-L F1 (%)` ↑ | `推理速度 (tok/s)` ↑ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `Qwen2.5-7B-Base`（未微调） | `1.0915` | `2.98` | `25.3%` | `35.5%` | `82.2` |
| `Qwen2.5-32B-4bit`（未微调） | `0.9771` | `2.66` | `23.3%` | `34.7%` | `30.9` |
| `7B-LoRA-v1` (`r=16, 3ep`) | `0.6341` | `1.89` | `40.0%` | `53.7%` | `73.9` |
| `7B-LoRA-v2` (`r=32, 3ep`) | `0.6279` | `1.87` | `40.7%` | `54.6%` | `82.5` |
| `7B-LoRA-v3` (`rsLoRA r=64, 5ep`) | `0.8811` | `2.41` | `44.3%` | **`63.3%`** | `81.5` |
| **`7B-LoRA-v4` (`rsLoRA r=64, 2ep`)** | **`0.5942`** | **`1.81`** | `41.7%` | `59.8%` | **`83.7`** |
| `Distill-v1` (`r=16, α=0.5, 2ep`) | `0.8595` | `2.36` | `13.9%` | `41.0%` | `82.6` |
| **`Distill-v2` (`rsLoRA r=64, α=0.35, 3ep`)** | **`0.5949`** | **`1.81`** | **`45.1%`** | `56.1%` | `83.2` |

> 详见完整报告：[result/8模型全维度评测报告.md](result/8模型全维度评测报告.md)

---

## 📁 仓库目录结构

```text
├── backend/                  # FastAPI 后端（三端鉴权 / RAG 检索 / LangGraph 审查工作流）
├── frontend/                 # Vue 3 + Element Plus 三端前端（客户 / 律师 / 管理员）
├── data/
│   ├── sft/                  # 1,008 条多领域微调与评测数据集（含 by_task 拆分）
│   └── knowledge_base/       # 本地法律知识库（法条原文 / 风险规则JSON / 12类文书与材料清单 / 典型案例）
├── scripts/                  # 数据集蒸馏、LoRA 微调、32B→7B 白盒蒸馏、8模型评测与监控脚本
├── result/                   # 消融实验日志（v1~v4）与 8 模型评测报告
└── logs/server/              # 服务器训练、编译与量化完整日志镜像
```

---

## 🚀 快速启动（8GB 显存本地部署）

### 1. 导入量化专有模型至 Ollama
```bash
ollama create law-qwen:v4 -f models/gguf/Modelfile.v4
# 或使用蒸馏版：
ollama create law-qwen:distill-v2 -f models/gguf/Modelfile.distill-v2
```

### 2. 启动后端服务
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. 启动前端界面
```bash
cd frontend
npm install
npm run dev
```
访问 `http://localhost:5173`，可使用预设演示账号体验三端协同：
- **客户咨询端**：`client_demo` / `client123`
- **律师工作台**：`L001` / `lawyer123`
- **管理后台**：`admin` / `admin123`
