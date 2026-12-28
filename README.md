<div align="center">

<img src="docs/assets/cover.png" alt="律所法律服务智能体系统封面" width="100%" />

<br/>

# ⚖️ 律所法律服务智能体系统
### Law Firm Legal Service Agent & 28-Layer Transformer Model Inspector

**96GB 算力蒸馏微调 → 8GB 显存端侧私有化部署 ｜ RAG 法条溯源 × LangGraph 合同审查 × 三端人机协同 × 白盒模型透视实验室**

<p>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" /></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" /></a>
  <a href="https://vuejs.org/"><img src="https://img.shields.io/badge/Vue-3.5-4FC08D?style=for-the-badge&logo=vuedotjs&logoColor=white" alt="Vue 3" /></a>
  <a href="https://github.com/langchain-ai/langgraph"><img src="https://img.shields.io/badge/LangGraph-StateGraph-1B2A4A?style=for-the-badge" alt="LangGraph" /></a>
  <a href="https://ollama.com/"><img src="https://img.shields.io/badge/Ollama-GGUF%20Q4__K__M-0B1324?style=for-the-badge" alt="Ollama" /></a>
  <a href="docs/demo/walkthrough.mp4"><img src="https://img.shields.io/badge/🎬%20完整功能演示视频-点击观看-C99B3B?style=for-the-badge" alt="Demo Video" /></a>
</p>

<p>
  <a href="#-核心指标一览">核心指标</a> •
  <a href="#-模型透视实验室model-inspector">模型透视</a> •
  <a href="#️-系统全栈架构">系统架构</a> •
  <a href="#-8-模型全维度消融实验">8 模型消融</a> •
  <a href="#-三端商业级工作台">三端工作台</a> •
  <a href="#-快速启动8gb-显存本地部署">快速启动</a>
</p>

</div>

---

## 📊 核心指标一览

<table align="center" width="100%">
  <tr>
    <td align="center" width="25%">
      <h3>4.36 GiB</h3>
      <sub><b>8GB 显存流畅私有化</b><br/>7.62B 参数 Q4_K_M 量化<br/>数据 100% 不出律所</sub>
    </td>
    <td align="center" width="25%">
      <h3>0.5942 / 1.81</h3>
      <sub><b>全场最低 Val Loss & PPL</b><br/>7B-LoRA-v4 精准收敛<br/>吞吐达 <code>83.7 tok/s</code></sub>
    </td>
    <td align="center" width="25%">
      <h3>45.1% (+78%)</h3>
      <sub><b>法条引用召回率</b><br/>32B→7B 白盒蒸馏 v2<br/>反超未微调基座近一倍</sub>
    </td>
    <td align="center" width="25%">
      <h3>28 层实算透视</h3>
      <sub><b>GGUF 白盒可解释实验室</b><br/>3D 结构 + CPU 前向计算<br/>注意力矩阵 + 延迟回放</sub>
    </td>
  </tr>
</table>

> [!IMPORTANT]
> **解决行业核心痛点**：中小型律所受《数据安全法》《个人信息保护法》约束严禁案件数据上云，且本地硬件通常仅 **8GB 显存**。本项目在 **96GB RTX PRO 6000 Blackwell** 服务器完成数据构建、LoRA 迭代与 32B→7B 白盒蒸馏，再量化部署至本地 Ollama，构建集**客户流式咨询、LangGraph 合同初审、律师留痕定稿、管理风控审计、28 层模型透视**于一体的全栈工程。

---

## 🔬 模型透视实验室（Model Inspector）

登录后点击任一工作台顶部的 **「模型透视」** 即可进入独立可视化实验室（按 `Esc` 返回原页面；咨询、试跑与文书等工作台任务仍会继续，独立的逐层实验随窗口关闭而停止）。

<table width="100%">
  <tr>
    <td width="50%" valign="top">
      <h4>🧱 1. 模型结构（<code>Architecture.vue</code> &amp; <code>NetworkScene.vue</code>）</h4>
      <ul>
        <li><b>3D 交互视角</b>：支持拖动旋转，放大后拖动平移，直观纵览 28 层解码器与数据流。</li>
        <li><b>单层深度拆解</b>：点选任意解码层即可展开分组查询注意力（GQA）、门控前馈网络（FFN）与两条残差路径。</li>
        <li><b>维度与显存推演</b>：底部切换 <b>预填充（Prefill）</b> 与 <b>逐词生成（Decode）</b>，实时推演逻辑张量形状与 KV Cache 占用（按 2 字节/元素、每层各一组 K/V 计算）。</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h4>🧪 2. 逐层实验（<code>LayerLab.vue</code> / <code>AttentionMap.vue</code> / <code>Prediction.vue</code>）</h4>
      <ul>
        <li><b>真权重 CPU 前向实算</b>：直接解量化 <code>law-qwen:v4</code> 的 <code>Q4_K</code> / <code>Q6_K</code> 权重跑完 28 层（<code>POST /api/model/forward</code>）。</li>
        <li><b>Token 级与层内探测</b>：选中任意 Token 回放 28 层激活变化；点选归一化、注意力、FFN 或残差节点查看实算数据并跳转维度推演。</li>
        <li><b>注意力矩阵与词表续写</b>：查看每头 RoPE 前 Q/K/V 均方根、真实因果下三角矩阵，以及 <code>152,064</code> 词表 Top-8 Softmax、熵、温度调节与交互式续写/撤回。</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h4>📊 3. 权重分布（<code>Weights.vue</code>）</h4>
      <ul>
        <li>完整绘制 <code>law-qwen:v4</code> 全部 28 层注意力与前馈网络的两组 <b>RMSNorm 缩放权重热力图</b>（每格汇总 128 个连续通道）。</li>
        <li>注：结构图中的数据流动画为计算过程示意，Ollama 聊天接口未提供逐层激活值或注意力矩阵。</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h4>⏱️ 4. 运行追踪 &amp; 🏆 5. 模型评测（<code>Runtime.vue</code> / <code>Benchmarks.vue</code>）</h4>
      <ul>
        <li><b>独立试跑追踪</b>：复用真实输入风控、法条检索与本地推理流程（不污染业务会话），绘制毫秒级累计字符曲线、解码速率与 Token 统计，支持拖动回放正文并一键跳转逐层实验。</li>
        <li><b>八模型交互评测</b>：读取 <code>result/eval_8models_report.json</code>，支持按任意指标动态排序与单模型详情展开。</li>
      </ul>
    </td>
  </tr>
</table>

### `law-qwen:v4` 实装规格（源自 `frontend/src/model/v4.json` GGUF 快照）

| 基础架构 | 总参数量 | 解码层 / 隐藏维 | 注意力（GQA） | SwiGLU FFN | 词表 / 上下文 | 量化与体积 | 张量分布 |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Qwen2.5 Decoder` | **`7.62B`**<br/>`7,615,616,512` | **`28`** 层<br/>`3,584` 维 | **`28Q / 4KV`**<br/>`7:1` 分组共享 | **`18,944`** 维 | `152,064` 词表<br/>`32,768` 上下文 | **`Q4_K_M`**<br/>`4.36 GiB` | `Q4_K`: 169<br/>`F32`: 141 · `Q6_K`: 29 |

> [!TIP]
> **无权重离线也可完整体验**：前端内置 `frontend/src/model/v4.json` 结构快照与 `frontend/src/model/forward-example.json` 示例实算记录，即使未放置 GGUF 权重文件仍可流畅浏览 3D 结构与示例记录；本机配置 `law-qwen:v4` 权重与分词器后即可解锁实时 CPU 前向实算与逐层耗时统计。

<details>
<summary><b>📖 展开查看：如何对照一次试跑与逐层实验 &amp; 实验计算环境细节</b></summary>

#### 如何对照一次试跑与逐层实验
1. 在**「运行追踪」**中点击「运行一次」：横轴使用浏览器从发送请求起算的毫秒数，曲线记录首段至末段的累计字符数；拖动曲线或点击「回放输出」查看当时的试跑正文。普通咨询和文书的时间轴只记录计数和到达时间，网络缓冲会影响到达间隔，后台的首段响应和 Ollama 解码速率单独列出。
2. 点击**「用问题原文做逐层实验」**，确认原文后点击「运行实验」：同一问题并列显示原文分词数和试跑服务上报的输入量（咨询包含系统提示、参考法条和聊天模板；实验只对原文做一次独立的 CPU 前向计算，不读取咨询的中间值，也不附加历史或检索结果）。
3. 在**「层内计算」**选择查询头：Q、K、V 显示旋转位置编码前各头的均方根，每 7 个查询头共用一组 K、V。「查看此头的注意力」跳到实际因果注意力矩阵，沿行查看所选位置对各个已出现位置的分配，斜纹表示被屏蔽的未来位置（注意力和激活幅度无法证明法律依据或解释因果关系）。
4. 右侧始终使用第 28 层的末位置输出：最终归一化后从 `3,584` 维投影到 `152,064` 个分数，在整个词表上计算 Softmax 及熵，界面列出前 8 名；调温度可对照概率变化，选择可单独解码的候选项接到原文后重新分词并计算下一步，或撤回最近一次续写。

#### 实验的计算环境与快照重建
- 安装 `backend/requirements.txt` 中的依赖。后端读取 `models/gguf/law-qwen2.5-7b-v4-q4_k_m.gguf` 和 `result/7BLora/v4/lora_adapter/tokenizer.json`。计算顺序和解量化布局分别参考 [llama.cpp 的 Qwen2 实现](https://github.com/ggml-org/llama.cpp/blob/master/src/models/qwen2.cpp) 和 [GGUF 量化实现](https://github.com/ggml-org/llama.cpp/blob/master/gguf-py/gguf/quants.py)。后端按块展开 `Q4_K`、`Q6_K` 权重，以浮点矩阵乘法计算，和 Ollama 的量化算子可能有数值差异。
- 登录后可调用 `POST /api/model/forward`：限 160 个字符且分词后为 1 至 32 个 Token，每个后端进程同时只运行一个实验。首次加载分词器和编译计算函数可能较慢。接口按层发送分词、嵌入统计、层统计、各头注意力下三角矩阵和最终候选信息，不写入咨询历史；点击停止后保留上次完整结果。
- 重新量化同一模型后，可在项目根目录运行以下命令重建前端快照：
  ```bash
  python scripts/export_model_profile.py     # 重建 frontend/src/model/v4.json
  python scripts/export_forward_example.py   # 重建 frontend/src/model/forward-example.json
  ```

</details>

---

## 🏗️ 系统全栈架构

```mermaid
flowchart TB
    classDef navy fill:#13203d,stroke:#38bdf8,stroke-width:1.5px,color:#f8fafc
    classDef gold fill:#2d2210,stroke:#dfb65d,stroke-width:1.5px,color:#fef3c7
    classDef emerald fill:#0f2e22,stroke:#34d399,stroke-width:1.5px,color:#ecfdf5
    classDef slate fill:#1e293b,stroke:#94a3b8,stroke-width:1px,color:#e2e8f0

    subgraph FE["前端交互层 · Vue 3 + Element Plus（商业级 LegalTech UI + SSE 实时流式）"]
        C["💬 客户法律服务中心<br/>多轮 RAG 咨询 / 拖拽合同初审 / 12类文书起草"]:::navy
        L["⚖️ 执业律师工作台<br/>待办复核 / Diff 版本留痕 / 法规精准检索"]:::emerald
        A["🛡️ 管理与风控后台<br/>知识库版本入库 / Agent 审计抽检 / 敏感词风控"]:::gold
        MI["🔬 模型透视实验室（Model Inspector）<br/>3D 28层结构 / 逐层实算 / 注意力热力图 / 运行追踪"]:::navy
    end

    subgraph BE["后端服务层 · FastAPI + SQLAlchemy + JWT RBAC（端口 8010）"]
        API["RESTful & SSE 零超时流式网关"]:::slate
        LG["LangGraph 合同审查状态图<br/>条款提取 → 风险识别 → 修改建议 → 初审报告"]:::emerald
        RAG["本地法律 RAG 引擎<br/>按【第X条】结构化切分 + 向量/关键词混合检索"]:::navy
        FP["GGUF 白盒前向计算引擎<br/>Q4_K / Q6_K 解量化 + 28层实算流式推送"]:::gold
    end

    subgraph AI["AI 模型与知识库层 · 100% 本地私有化（8GB 显存流畅运行）"]
        M["专有法律模型（4.36 GiB GGUF Q4_K_M）<br/>Ollama: law-qwen:v4 / law-qwen:distill-v2"]:::gold
        KB["本地知识库（data/knowledge_base）<br/>法条原文 / 风险规则JSON / 12类文书与材料清单 / 典型案例"]:::slate
    end

    C & L & A & MI --> API
    API --> LG & RAG & FP
    LG & RAG --> M & KB
    FP --> M
```

---

## 📈 8 模型全维度消融实验

在 **96GB NVIDIA RTX PRO 6000 Blackwell** 服务器上构建 **1,008 条**多领域法律微调数据集（覆盖 12 类民商事领域），完成 **4 版 LoRA / rsLoRA 调优**与 **2 版 32B→7B 白盒知识蒸馏**，并在 101 条留出验证集上完成全维度横向评测：

<div align="center">
  <img src="docs/assets/ablation-chart.svg" alt="8 模型消融评测可视化对比图" width="100%" />
</div>

### 模型迭代关键工程决策

| 演进阶段 | 核心调优策略 | 验证集发现与结论 |
| :--- | :--- | :--- |
| **LoRA v1 → v2** | 秩容量 `r=16 → 32` + 学习率微调 | `Val Loss` 由 `0.6341` 降至 `0.6279`，法条召回提升至 `40.7%` |
| **LoRA v3** | 引入 `rsLoRA (r=64, α=128)`，训练拉长至 `5 Epochs` | 第 2 轮即达最优拐点（`0.5425`），第 3–5 轮明显过拟合，最终反弹至 `0.8811` |
| **★ LoRA v4（主模型）** | 精准收敛至 **`2 Epochs`** + 强正则化（`dropout=0.15, wd=0.08, lr=5e-5`） | 取得全场最低 **`Val Loss = 0.5942`**（`PPL = 1.81`）与最高吞吐 **`83.7 tok/s`** |
| **★ Distill v2（白盒蒸馏）** | 同源词表 `Qwen2.5-32B`（NF4）教师 Logits KL 散度 + `rsLoRA r=64, α=0.35` | 取得全场最高**法条引用召回率 `45.1%`**，反超未微调 32B/7B 基座近一倍 |

<details>
<summary><b>📋 展开查看：8 模型完整评测数据表 &amp; 96GB 服务器训练监控截图</b></summary>

<br/>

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

> 完整评测分析见：[result/8模型全维度评测报告.md](result/8模型全维度评测报告.md)

<br/>
<div align="center">
  <img src="docs/assets/training-gpu.png" alt="RTX PRO 6000 Blackwell 96GB 训练现场监控" width="85%" />
  <br/>
  <sub>96GB NVIDIA RTX PRO 6000 Blackwell 服务器满载训练与蒸馏现场监控</sub>
</div>

</details>

---

## 💻 三端商业级工作台

<table width="100%">
  <tr>
    <td width="33%" valign="top">
      <h4>💬 客户法律服务中心</h4>
      <ul>
        <li>多轮对话式 RAG 咨询（首字 <code>&lt;1s</code>，右侧实时匹配法条原文与类案）</li>
        <li>拖拽上传 <code>.docx/.pdf/.txt</code>，LangGraph 四阶段实时推送审查进度</li>
        <li>12 类法律文书逐字流式起草，自动附带证据清单与 <code>.md</code> 导出</li>
        <li>个人中心支持恢复历史会话、查阅律师终稿与复核意见</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h4>⚖️ 执业律师工作台</h4>
      <ul>
        <li>KPI 看板实时统计咨询量、待复核与已归档合同</li>
        <li>按状态筛选待办队列，支持合同原文、AI 风险清单与终稿分标签核验</li>
        <li>提交定稿自动生成 <b>AI 初稿 vs 律师终稿 Diff</b> 与完整版本时间线</li>
        <li>内置本地法规与类案精准检索工具</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h4>🛡️ 系统管理与风控台</h4>
      <ul>
        <li>知识库一键重新切片向量化入库与版本号切换</li>
        <li>全链路 Agent 工作流执行日志监控与人工合规抽检（合规/标记）</li>
        <li>三端账号 RBAC 权限管理与启停控制</li>
        <li>执业合规敏感词动态拦截/告警规则配置</li>
      </ul>
    </td>
  </tr>
</table>

---

## 📁 仓库目录结构

```text
├── backend/
│   ├── app/
│   │   ├── agents/           # LangGraph 四阶段合同审查状态图
│   │   ├── rag/              # 本地法律知识库向量化与结构化法条检索
│   │   ├── routers/          # 客户 / 律师 / 管理后台 / 模型透视 API（含 SSE 流式）
│   │   └── services/         # Ollama 零超时流式客户端 + GGUF Q4_K/Q6_K 白盒前向引擎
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
├── result/                   # 消融实验日志（v1~v4）、v4 分词器配置与 8 模型全维度评测报告
├── docs/
│   ├── assets/               # 封面视觉图、8 模型消融对比矢量图、96GB 训练监控截图
│   └── demo/                 # 完整系统功能演示视频（walkthrough.mp4）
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
运行后端单元测试：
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

访问 `http://localhost:5173`（Windows 用户也可直接运行根目录 `启动律所智能体系统.bat` 一键启动），使用内置演示账号一键体验三端协同与 **「模型透视」**：

| 角色工作台 | 演示账号 | 演示密码 | 核心体验路径 |
| :--- | :---: | :---: | :--- |
| **客户法律服务中心** | `client_demo` | `client123` | RAG 流式咨询 → 拖拽合同初审 → 12 类文书起草 → 顶部「模型透视」 |
| **执业律师工作台** | `L001` | `lawyer123` | 合同待办复核 → 编辑终稿 → Diff 留痕对比 → 法规精准检索 |
| **系统管理与风控台** | `admin` | `admin123` | 知识库向量化版本 → Agent 审计抽检 → 用户与敏感词风控 |

---

<div align="center">
  <sub>Built with ❤️ for Privacy-First Legal AI · Powered by Qwen2.5-7B-v4 · FastAPI · LangGraph · Vue 3 · Ollama</sub>
</div>
