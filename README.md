# ⚖️ 律所法律服务智能体系统（Law Firm Legal Service Agent）

> **96GB 算力蒸馏微调 → 8GB 显存端侧私有化部署 ｜ RAG 法条溯源 × LangGraph 合同审查状态图 × 三端人机协同**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1C3C3C)](https://github.com/langchain-ai/langgraph)
[![Ollama](https://img.shields.io/badge/Ollama-Local%20GGUF%20Q4__K__M-000000)](https://ollama.com/)

---

## 产品演示

[![律所法律服务系统演示封面](docs/demo/cover.png)](https://github.com/pk123oss/law-firm-legal-agent/raw/refs/heads/main/docs/demo/walkthrough.mp4)

[下载完整演示视频（MP4，1080p，3 分 25 秒）](https://github.com/pk123oss/law-firm-legal-agent/raw/refs/heads/main/docs/demo/walkthrough.mp4)

视频使用示例业务数据展示客户咨询、合同审查、律师复核、文书起草和管理后台。从 01:56 起可查看本地运行追踪，从 02:17 起可查看三维模型结构、逐层计算和下一词预测。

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
仓库包含可直接查看的模型快照和逐层示例。自行部署前，请将对应的 GGUF 权重和 Modelfile 放在 `models/gguf/` 目录。运行自定义逐层实验还需要文末列出的配套分词器。

```bash
ollama create law-qwen:v4 -f models/gguf/Modelfile.v4
# 或使用蒸馏版：
ollama create law-qwen:distill-v2 -f models/gguf/Modelfile.distill-v2
```

### 2. 启动后端服务
在 `backend/.env` 中设置 `OLLAMA_MODEL=law-qwen:v4` 即可使用项目的 v4 模型。前端开发代理连接后端的 8010 端口。

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload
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

## 模型透视

登录后点击任一工作台顶部的 **模型透视**。按 Esc 返回原页面。咨询、试跑和文书等工作台任务仍会继续，独立的逐层实验随窗口关闭而停止。

- **模型结构** 支持拖动旋转，放大后可拖动平移。点选解码器中的一层，再点“单层拆解”，查看分组查询注意力、前馈网络和两条残差路径。底部可切换预填充和逐词生成，查看单条序列的逻辑张量形状。KV 缓存按每个元素 2 字节、每层各一组 K 和 V 计算，不含内存分配开销。
- **逐层实验** 输入短文本，直接使用项目的 v4 量化权重计算 28 个解码层。在输入序列中选一个 Token，点击柱状图或回放层间变化。在“层内计算”点选归一化、注意力、门控前馈或残差节点，可以查看该位置的实算数据，也可以带着所选层、节点和序列长度进入维度推演。
- **权重分布** 展示 v4 模型每层的两组 RMSNorm 缩放权重，每格汇总 128 个连续通道。结构图中的数据流动画是计算过程示意，Ollama 聊天接口未提供逐层激活值或注意力矩阵。
- **运行追踪** 可用“运行一次”发送独立测试问题，走相同的输入检查、检索与本地推理流程，不创建咨询会话或业务日志。客户工作台的咨询、文书和合同审查也有各自的追踪入口。只有法条进入咨询提示，类案仅在界面显示。计数来自 Ollama 返回值，流式片段数与 Token 数分开统计。每种任务仅在当前页面内存中保留最近一次追踪，刷新即清空。常规业务历史仍照常保存。
- **模型评测** 从 `result/eval_8models_report.json` 读取八模型报告。点击指标切换排序，点击某行查看该模型的详细数据。

结构和权重来自 `frontend/src/model/v4.json` 中的 GGUF 快照。若本机配置的模型与快照信息不符或 Ollama 离线，页面会单独提示。重新量化同一模型后可在项目根目录运行 `python scripts/export_model_profile.py` 重建快照，前端无需直接访问权重文件。后端测试可在 `backend` 目录运行 `python -m unittest discover -s tests -v`。

### 如何对照一次试跑与逐层实验

1. 在“运行追踪”中点击“运行一次”。图中横轴使用浏览器从发送请求起算的毫秒数，曲线记录首段至末段的累计字符数。拖动曲线或点击“回放输出”查看当时的试跑正文。普通咨询和文书的时间轴只记录计数和到达时间。网络缓冲会影响到达间隔，后台的首段响应和 Ollama 解码速率单独列出。
2. 点击“用问题原文做逐层实验”，确认原文后点击“运行实验”。同一问题会并列显示原文分词数和试跑服务上报的输入量。咨询会包含系统提示、参考法条和聊天模板，实验只对原文做一次独立的 CPU 前向计算，不读取咨询的中间值，也不附加历史或检索结果。
3. 在“层内计算”选择查询头。Q、K、V 显示旋转位置编码前各头的均方根，每 7 个查询头共用一组 K、V。“查看此头的注意力”会跳到实际因果注意力矩阵。沿行查看所选位置对各个已出现位置的分配，斜纹表示被屏蔽的未来位置。注意力和激活幅度无法证明法律依据或解释因果关系。
4. 右侧始终使用第 28 层的末位置输出。最终归一化后，从 3,584 维投影到 152,064 个分数，在整个词表上计算 Softmax 及熵，界面列出前 8 名。调温度可以对照概率变化，概率表示下一 Token 的可能性。选择可单独解码的候选项，接到原文后重新分词并计算下一步，或撤回最近一次续写。

### 实验的计算环境

- 安装 `backend/requirements.txt` 中的依赖。后端读取 `models/gguf/law-qwen2.5-7b-v4-q4_k_m.gguf` 和 `result/7BLora/v4/lora_adapter/tokenizer.json`。计算顺序和解量化布局分别参考 [llama.cpp 的 Qwen2 实现](https://github.com/ggml-org/llama.cpp/blob/master/src/models/qwen2.cpp) 和 [GGUF 量化实现](https://github.com/ggml-org/llama.cpp/blob/master/gguf-py/gguf/quants.py)。后端按块展开 Q4_K、Q6_K 权重，以浮点矩阵乘法计算，和 Ollama 的量化算子可能有数值差异。
- 登录后可调用 `POST /api/model/forward`。限 160 个字符且分词后为 1 至 32 个 Token，每个后端进程同时只运行一个实验。首次加载分词器和编译计算函数可能较慢。接口按层发送分词、嵌入统计、层统计、各头注意力下三角矩阵和最终候选信息，不写入咨询历史。点击停止后保留上次完整结果，后台在下一次数据返回时检查取消状态。
- “示例实算记录”按需载入 `frontend/src/model/forward-example.json`，不包含机器耗时。可在项目根目录执行 `python scripts/export_forward_example.py` 重新生成。缺少权重或分词器时，仍可查看该记录。“本次实算”才显示本次 CPU 总耗时和每层耗时。
