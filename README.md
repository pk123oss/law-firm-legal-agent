<div align="center">

<img src="docs/assets/cover.png" alt="律所法律服务智能体系统封面" width="100%" />

# ⚖️ 律所法律服务智能体系统（Law Firm Legal Service Agent）

**96GB 算力蒸馏微调 → 8GB 显存端侧私有化部署 ｜ RAG 法条溯源 × LangGraph 合同审查 × 三端人机协同 × 28 层 Transformer 模型透视实验室**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph-1C3C3C)](https://github.com/langchain-ai/langgraph)
[![Ollama](https://img.shields.io/badge/Ollama-GGUF%20Q4__K__M-000000)](https://ollama.com/)
[![Model](https://img.shields.io/badge/Model-law--qwen%3Av4%20(7.62B)-C99B3B)](#一-模型透视与白盒可解释性model-inspector)

[核心亮点](#-核心工程亮点) • [模型透视](#-模型透视与白盒可解释性model-inspector) • [系统架构](#️-系统架构) • [8 模型消融实验](#-模型迭代与-8-模型全维度消融实验) • [快速启动](#-快速启动8gb-显存本地部署)

</div>

---

## 🎯 项目背景与核心痛点

中小型律所日常面临大量重复性法律咨询（劳动纠纷、婚姻家事、民间借贷、房屋租赁等）与合同初审工作；受《数据安全法》《个人信息保护法》规制，**敏感案件数据严禁上云**，且中小律所本地硬件预算有限（常见仅 **8GB 显存**）。

本项目完整打通**“96GB 服务器微调蒸馏 → 4-bit GGUF 量化 → 8GB 端侧全本地 SSE 流式运行 → 28 层 Transformer 白盒可解释性透视”**工程闭环：

- **🔒 敏感数据 100% 不出所**：Ollama 本地推理、离线中文向量库、SQLite/MySQL 业务数据全链路私有化运行。
- **🤝 三端人机协同闭环**：`客户法律服务中心（SSE 流式）` → `LangGraph 四阶段合同初审` → `执业律师工作台（Diff 留痕定稿）` → `管理与风控后台（知识库版本 & Agent 审计抽检）`。
- **🔬 深度模型透视（Model Inspector）**：直接解析本项目量化后的 `law-qwen:v4` GGUF 权重，提供 **3D 交互式 28 层解码器结构拆解**、**真实 CPU 28 层逐层前向实算实验**、**逐头因果注意力矩阵**、**RMSNorm 权重分布热力图**与**端到端推理延迟追踪**。

---

## ✨ 核心工程亮点

| 维度 | 核心能力与技术实现 |
| :--- | :--- |
| **私有化模型定制** | 基于 `Qwen2.5-7B-Instruct` 经历 **4 版 LoRA / rsLoRA 迭代**与 **2 版 32B→7B 白盒蒸馏**，量化为 `4.36 GiB` `Q4_K_M` GGUF，8GB 显存流畅推理 |
| **商业级零超时流式体验** | 咨询、合同四节点审查、12 类法律文书起草全链路 **SSE 实时流式输出**；修复 ChatML 模板与停止词后，RAG 咨询首字延迟 `< 1s`、完整作答 `~2.7s` |
| **LangGraph 合同审查闭环** | `条款提取 → 风险识别 → 修改建议 → 初审报告` 四阶段状态图实时推送进度，同步落库至律师待办工作台并保留 Diff 与版本时间线 |
| **28 层模型白盒透视台** | 任一工作台顶部一键进入 **模型透视**，支持 3D 解码器单层拆解、GGUF `Q4_K`/`Q6_K` 实算前向传播、逐头注意力矩阵、词表 Top-8 Softmax 温度续写与试跑延迟回放 |

---

## 🔬 模型透视与白盒可解释性（Model Inspector）

登录后点击任一工作台顶部的 **「模型透视」** 即可进入独立可视化实验室（按 `Esc` 返回原页面；咨询、试跑与文书任务仍在后台保持运行，独立逐层实验随窗口关闭而停止）。

### `law-qwen:v4` 实装模型规格（来自 `frontend/src/model/v4.json` GGUF 快照）

| 参数项 | 规格数值 | 参数项 | 规格数值 |
| :--- | :--- | :--- | :--- |
| **基础架构** | Qwen2.5 Decoder-Only Transformer | **量化格式 / 体积** | `Q4_K_M` · `4.36 GiB` (`4,683,080,192 B`) |
| **总参数量** | `7,615,616,512`（7.62B） | **张量量化分布** | `Q4_K`: 169 · `F32`: 141 · `Q6_K`: 29 |
| **解码器层数 / 隐藏维度** | `28` 层 · `3,584` 维 | **注意力机制（GQA）** | `28` Query Heads / `4` KV Heads（7:1 分组共享） |
| **前馈网络（SwiGLU FFN）** | `18,944` 维 | **词表 / 上下文长度** | `152,064` Tokens · `32,768` Context |

### 五大透视子模块

1. **🧱 模型结构（`Architecture.vue` & `NetworkScene.vue`）**
   - 支持 **3D 拖动旋转**，放大后可拖动平移；点选 28 层解码器中的任意一层进入**「单层拆解」**，直观查看分组查询注意力（GQA）、门控前馈网络（FFN）与两条残差路径。
   - 底部支持切换 **预填充（Prefill）** 与 **逐词生成（Decode）** 模式，动态推演单条序列的逻辑张量形状与 KV Cache 显存占用（按每元素 2 字节、每层各一组 K/V 计算，不含分配开销）。
2. **🧪 逐层实验（`LayerLab.vue` / `LayerFlow.vue` / `AttentionMap.vue` / `Prediction.vue`）**
   - 输入短文本后，后端直接读取 `law-qwen:v4` 量化权重并在 CPU 上执行 **28 层完整前向计算**（`POST /api/model/forward`）。
   - 支持选中任意输入 Token 回放 28 层激活变化；在「层内计算」点选归一化、注意力、门控前馈或残差节点查看实算统计，并可带入所选层、节点与序列长度跳转维度推演。
   - 支持按查询头查看 RoPE 前 Q/K/V 均方根及**真实因果注意力下三角矩阵**（斜纹表示未来位置屏蔽），以及第 28 层末位置经最终 RMSNorm 投影至 `152,064` 词表的 **Top-8 概率、熵、温度调节与交互式续写/撤回**。
3. **📊 权重分布（`Weights.vue`）**
   - 展示 `law-qwen:v4` 全部 28 层注意力与前馈网络的两组 **RMSNorm 缩放权重热力图**（每格汇总 128 个连续通道）。
   - > 注：结构图中的数据流动画为计算过程示意，Ollama 聊天接口不返回逐层激活值或注意力矩阵。
4. **⏱️ 运行追踪（`Runtime.vue` & `StreamTimeline.vue`）**
   - 支持在「运行追踪」中点击「运行一次」发送独立试跑问题，复用相同的风控检查、法条检索与本地推理流程（不污染正式咨询会话与业务日志）。
   - 实时绘制首段至末段累计字符曲线、记录 Ollama 解码速率与 Token 计数（流式片段数与 Token 数分开统计），支持拖动曲线回放正文，并可一键跳转**「用问题原文做逐层实验」**进行对照分析。
5. **🏆 模型评测（`Benchmarks.vue`）**
   - 直接读取 `result/eval_8models_report.json`，支持按 `Val Loss`、`PPL`、`法条引用召回率`、`ROUGE-L`、`推理速度` 点击排序与单模型详情展开。

<details>
<summary><b>📖 展开查看：如何对照一次试跑与逐层实验 & 实验计算环境说明</b></summary>

#### 如何对照一次试跑与逐层实验
1. 在**「运行追踪」**中点击「运行一次」：横轴使用浏览器从发送请求起算的毫秒数，曲线记录首段至末段的累计字符数；拖动曲线或点击「回放输出」查看试跑正文。普通咨询与文书的时间轴仅记录计数与到达时间，后台首段响应与 Ollama 解码速率单独列出。
2. 点击**「用问题原文做逐层实验」**，确认原文后点击「运行实验」：并列显示原文分词数与试跑服务上报的输入量（咨询会包含系统提示、参考法条和聊天模板；实验仅对原文做一次独立 CPU 前向计算，不读取咨询中间值，也不附加历史或检索结果）。
3. 在**「层内计算」**选择查询头：Q、K、V 显示旋转位置编码前各头的均方根，每 7 个查询头共用一组 K、V。「查看此头的注意力」可跳转至实际因果注意力矩阵，沿行查看所选位置对已出现位置的权重分配（注意力和激活幅度用于机制观测，不能直接证明法律依据或因果关系）。
4. 右侧始终基于第 28 层末位置输出：经最终归一化后从 `3,584` 维投影至 `152,064` 个词表分数，计算全词表 Softmax 与熵并列出 Top-8；可调节温度对照概率分布变化，并选择可单独解码的候选 Token 续写或撤回。

#### 实验的计算环境与快照重建
- 安装 `backend/requirements.txt` 依赖后，后端读取 `models/gguf/law-qwen2.5-7b-v4-q4_k_m.gguf` 与 `result/7BLora/v4/lora_adapter/tokenizer.json`；计算顺序与解量化布局参考 [llama.cpp Qwen2 实现](https://github.com/ggml-org/llama.cpp/blob/master/src/models/qwen2.cpp) 与 [GGUF 量化实现](https://github.com/ggml-org/llama.cpp/blob/master/gguf-py/gguf/quants.py)（按块展开 `Q4_K`、`Q6_K` 权重进行浮点矩阵乘法，与 Ollama 量化算子可能存在细微数值差异）。
- 登录后可调用 `POST /api/model/forward`（限 160 字符且分词后 1–32 Token，单后端进程并发 1 个实验，按层流式推送分词、嵌入统计、层统计、各头注意力下三角矩阵与最终候选信息，不写入咨询历史）。
- **无权重离线浏览**：页面内置 `frontend/src/model/v4.json` 结构快照与 `frontend/src/model/forward-example.json` 示例实算记录，缺少本地权重文件时仍可完整体验结构拆解与示例记录浏览。重新量化后可在项目根目录执行：
  - `python scripts/export_model_profile.py`（重建 `v4.json`）
  - `python scripts/export_forward_example.py`（重建 `forward-example.json`）

</details>

---

## 🏗️ 系统架构

```mermaid
flowchart TB
    subgraph FE["前端交互层 · Vue 3 + Element Plus（商业级 LegalTech UI + SSE 流式）"]
        C["客户法律服务中心<br/>多轮 RAG 咨询 / 拖拽合同初审 / 12类文书起草"]
        L["执业律师工作台<br/>待办复核 / Diff 版本留痕 / 法规精准检索"]
        A["管理与风控后台<br/>知识库版本入库 / Agent 审计抽检 / 敏感词风控"]
        MI["模型透视实验室（Model Inspector）<br/>3D 28层结构 / 逐层实算 / 注意力热力图 / 运行追踪"]
    end

    subgraph BE["后端服务层 · FastAPI + SQLAlchemy + JWT RBAC"]
        API["RESTful & SSE 流式网关（端口 8010）"]
        LG["LangGraph 合同审查状态图<br/>条款提取 → 风险识别 → 修改建议 → 初审报告"]
        RAG["本地法律 RAG 引擎<br/>按【第X条】结构化切分 + 向量/关键词混合检索"]
        FP["GGUF 白盒前向计算引擎<br/>Q4_K / Q6_K 解量化 + 28层实算流式推送"]
    end

    subgraph AI["AI 模型与数据层 · 100% 本地私有化（8GB 显存流畅运行）"]
        M["专有法律模型（4.36 GiB GGUF Q4_K_M）<br/>Ollama: law-qwen:v4 / law-qwen:distill-v2"]
        KB["本地知识库（data/knowledge_base）<br/>法条原文 / 风险规则JSON / 12类文书与材料清单 / 典型案例"]
    end

    C & L & A --> API
    MI --> API
    API --> LG & RAG & FP
    LG & RAG --> M & KB
    FP --> M
```

---

## 🔬 模型迭代与 8 模型全维度消融实验

在 **96GB NVIDIA RTX PRO 6000 Blackwell** 服务器上构建 **1,008 条**多领域法律微调数据集（覆盖 12 类民商事领域），完成 **4 版 LoRA / rsLoRA 调优**与 **2 版 32B→7B 白盒知识蒸馏**，并在 101 条留出验证集上完成 8 模型全维度评测：

<details>
<summary><b>🖥️ 查看 96GB RTX PRO 6000 Blackwell 服务器训练现场监控截图</b></summary>

<br/>
<img src="docs/assets/training-gpu.png" alt="RTX PRO 6000 Blackwell 96GB 训练监控" width="85%" />

</details>

### 迭代演进思路
1. **LoRA v1 → v2**：扩大秩容量（`r=16 → 32`）并调整学习率，`Val Loss` 从 `0.6341` 降至 `0.6279`。
2. **LoRA v3（定位过拟合拐点）**：引入 `rsLoRA (r=64, alpha=128)` 并将训练轮次拉长至 5 轮，第 2 轮即达 `0.5425`，但第 3–5 轮出现明显过拟合（最终 `Val Loss` 反弹至 `0.8811`）。
3. **LoRA v4（生产推荐主模型）**：结合 v3 规律精准收敛至 **2 Epochs** 并加强正则化（`dropout=0.15, weight_decay=0.08, lr=5e-5`），取得全场最低 `Val Loss = 0.5942`（`PPL = 1.81`）与最高吞吐 `83.7 tok/s`。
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

> 详见完整评测报告：[result/8模型全维度评测报告.md](result/8模型全维度评测报告.md)

---

## 📁 仓库目录结构

```text
├── backend/
│   ├── app/
│   │   ├── agents/           # LangGraph 四阶段合同审查状态图
│   │   ├── rag/              # 本地法律知识库向量化与结构化法条检索
│   │   ├── routers/          # 客户 / 律师 / 管理后台 / 模型透视 API（含 SSE 流式）
│   │   └── services/         # Ollama 流式客户端 + GGUF Q4_K/Q6_K 实算前向引擎
│   └── tests/                # 后端单元测试（前向计算与模型透视接口校验）
├── frontend/
│   └── src/
│       ├── views/            # 登录页 / 客户法律服务中心 / 律师工作台 / 管理风控台
│       ├── model/            # 模型透视实验室（3D 结构、逐层实验、注意力矩阵、权重、追踪、评测）
│       └── styles/           # LegalTech 全局设计体系与微交互动效
├── data/
│   ├── sft/                  # 1,008 条多领域微调与评测数据集（含 by_task 拆分）
│   └── knowledge_base/       # 本地法律知识库（法条原文 / 风险规则JSON / 12类文书与材料清单 / 典型案例）
├── scripts/                  # 数据蒸馏、LoRA 微调、32B→7B 白盒蒸馏、8模型评测与快照导出脚本
├── result/                   # 消融实验日志（v1~v4）与 8 模型全维度评测报告
├── docs/assets/              # 展示封面与服务器训练监控素材
└── logs/server/              # 服务器训练、编译与量化完整日志镜像
```

---

## 🚀 快速启动（8GB 显存本地部署）

### 1. 导入量化专有模型至 Ollama
```bash
ollama create law-qwen:v4 -f models/gguf/Modelfile.v4
# 或使用 32B→7B 白盒蒸馏版：
ollama create law-qwen:distill-v2 -f models/gguf/Modelfile.distill-v2
```

### 2. 启动后端服务（端口 `8010`）
在 `backend/.env` 中配置 `OLLAMA_MODEL=law-qwen:v4`：
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload
```
运行后端测试：
```bash
cd backend
python -m unittest discover -s tests -v
```

### 3. 启动前端界面（端口 `5173`）
```bash
cd frontend
npm install
npm run dev
```
访问 `http://localhost:5173`，使用预设演示账号一键体验三端协同与「模型透视」：

| 角色工作台 | 演示账号 | 演示密码 | 核心功能 |
| :--- | :--- | :--- | :--- |
| **客户法律服务中心** | `client_demo` | `client123` | 多轮 RAG 法律咨询、拖拽合同初审、12 类文书流式起草、查看律师终稿 |
| **执业律师工作台** | `L001` | `lawyer123` | 合同待办复核、Diff 版本对比留痕、法条与类案精准检索 |
| **系统管理与风控台** | `admin` | `admin123` | 知识库向量化版本迭代、Agent 执行审计抽检、权限与敏感词合规 |
