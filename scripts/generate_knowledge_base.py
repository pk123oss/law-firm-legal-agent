"""
Generate organized local legal knowledge base & document templates via Volcengine Ark API:
- data/knowledge_base/laws/*.md (core statutes with article numbers)
- data/knowledge_base/contracts/*.md & risk_checklist.json (contract templates + LangGraph risk rules)
- data/knowledge_base/documents/*.md & document_catalog.json (12+ legal document templates + required files/evidence checklists)
- data/knowledge_base/cases/typical_cases.jsonl (typical cases for RAG similar-case retrieval)
"""
import argparse
import concurrent.futures
import json
import time
from pathlib import Path
import requests

BASE_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
MODEL = "doubao-seed-2-2-turbo-261215"


def call_ark(api_key: str, prompt: str, json_mode: bool = False, max_tokens: int = 3500) -> str:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": max_tokens,
        "thinking": {"type": "disabled"},
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    for attempt in range(3):
        resp = requests.post(BASE_URL, headers=headers, json=payload, timeout=90)
        if resp.status_code == 200:
            return resp.json()["choices"][0]["message"]["content"].strip()
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Ark failed: {resp.status_code} {resp.text[:200]}")


LAWS_SPECS = [
    ("劳动合同法与劳动争议重点法条.md", "请整理《中华人民共和国劳动合同法》及《劳动争议调解仲裁法》中最常用的核心法条（如第10、14、19、20、38、39、40、46、47、82、87条等），按【第X条】标题分段输出Markdown，保留准确法条编号与原文/核心规范内容，便于RAG按条切分。"),
    ("民法典婚姻家庭与继承重点法条.md", "请整理《中华人民共和国民法典》婚姻家庭编与继承编中最常用的核心法条（如第1042、1062、1063、1064、1076、1079、1084、1085、1087、1123、1127条等，以及彩礼司法解释核心规则），按【第X条】标题分段输出Markdown，保留准确法条编号与内容。"),
    ("民法典合同编与民间借贷重点法条.md", "请整理《中华人民共和国民法典》合同编（违约责任、定金、租赁合同、借款合同，如第577、584、585、586、670、680、705、712、725条等）及《最高人民法院关于审理民间借贷案件适用法律若干问题的规定》核心条款（利率上限、LPR四倍、砍头息、职业放贷人等），按【第X条】标题分段输出Markdown。"),
]

CONTRACT_SPECS = [
    ("标准劳动合同模板.md", "请生成一份规范、公平、要素齐全的《标准劳动合同模板》（Markdown格式），包含用人单位与劳动者信息、合同期限与试用期、工作内容与地点、工作时间与休假、劳动报酬、社会保险、保密与竞业限制提示、解除与终止、争议解决等完整条款。"),
    ("标准房屋租赁合同模板.md", "请生成一份规范的《标准房屋租赁合同模板》（Markdown格式），包含房屋基本情况、租赁期限、租金与押金退还规则、维修责任、转租限制、违约责任、提前解约条件、争议解决等完整条款。"),
    ("标准民间借贷合同模板.md", "请生成一份规范的《标准民间借贷（借款）合同模板》（Markdown格式），包含出借人与借款人信息、借款金额与交付方式（银行转账留痕）、借款期限、合规利率约定（不超过LPR四倍）、还款计划、担保条款、逾期违约责任、管辖约定等完整条款。"),
    ("标准商品买卖供货合同模板.md", "请生成一份规范的《标准商品买卖/供货合同模板》（Markdown格式），包含标的物名称规格数量、价款与结算方式、交货地点与验收标准、质量异议期、违约责任、不可抗力、争议解决等完整条款。"),
]

DOC_SPECS = [
    ("民事起诉状_民间借贷纠纷.md", "民事起诉状（民间借贷纠纷）"),
    ("民事起诉状_离婚纠纷.md", "民事起诉状（离婚纠纷）"),
    ("民事答辩状_通用模板.md", "民事答辩状（通用标准模板）"),
    ("民事上诉状_通用模板.md", "民事上诉状（通用标准模板）"),
    ("劳动争议仲裁申请书.md", "劳动争议仲裁申请书（含违法解除/欠薪/双倍工资请求示例）"),
    ("工伤认定申请书.md", "工伤认定申请书"),
    ("律师函_催收欠款货款.md", "律师函（催收借款/货款）"),
    ("律师函_违约及解除合同.md", "律师函（违约催告及解除合同通知）"),
    ("离婚协议书_标准版.md", "离婚协议书（含子女抚养、财产分割、债务承担）"),
    ("解除劳动关系通知书.md", "解除劳动关系通知书（用人单位版/劳动者被迫解除版）"),
    ("授权委托书_诉讼与仲裁.md", "授权委托书（一般代理/特别授权）"),
    ("证据清单及证明目的模板.md", "诉讼/仲裁证据清单及证明目的标准模板"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--base-dir", default="data/knowledge_base")
    args = parser.parse_args()

    base = Path(args.base_dir)
    for sub in ["laws", "contracts", "documents", "cases"]:
        (base / sub).mkdir(parents=True, exist_ok=True)

    tasks = []

    def run_and_save(path: Path, prompt: str, json_mode: bool = False):
        if path.exists() and path.stat().st_size > 200:
            return f"SKIP {path.name}"
        content = call_ark(args.api_key, prompt, json_mode=json_mode)
        path.write_text(content, encoding="utf-8")
        return f"OK {path.relative_to(base)} ({len(content)} chars)"

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = []
        for fname, prompt in LAWS_SPECS:
            futs.append(ex.submit(run_and_save, base / "laws" / fname, prompt))
        for fname, prompt in CONTRACT_SPECS:
            futs.append(ex.submit(run_and_save, base / "contracts" / fname, prompt))
        for fname, title in DOC_SPECS:
            p = f"""请生成一份可直接用于律所业务的【{title}】完整模板（Markdown格式），必须包含两个部分：
第一部分：文书标准正文模板（要素齐全，需填写处用 `[请填写：xxx]` 清晰标注）；
第二部分：办理该文书/业务【所需提交的文件、材料与证据清单】（逐条列出原件/复印件要求及注意事项）。"""
            futs.append(ex.submit(run_and_save, base / "documents" / fname, p))

        # Risk checklist JSON
        risk_prompt = """请生成一份用于合同审查智能体（LangGraph风险识别节点）的《常见合同风险条款审查规则库》严格JSON对象，键为 "risk_rules"，值为数组（至少包含15条覆盖劳动合同、民间借贷、房屋租赁、买卖/服务合同的高频风险规则）。
每条规则包含字段：
- "rule_id": 如 "RISK-LABOR-01"
- "contract_type": 合同类型
- "risk_name": 风险点名称
- "risk_level": "高" | "中" | "低"
- "trigger_patterns": 常见违规或陷阱表述关键词数组
- "legal_basis": 对应中国现行法律及条号
- "standard_suggestion": 标准修改建议"""
        futs.append(ex.submit(run_and_save, base / "contracts" / "常见合同风险条款审查清单.json", risk_prompt, True))

        # Typical cases JSONL (2 batches of 8 cases)
        for batch_idx, domain in enumerate(["劳动纠纷与民间借贷", "婚姻家事与房屋租赁/买卖"]):
            case_prompt = f"""请生成8个中国高频民事典型案例（聚焦：{domain}），返回严格JSON对象，键为 "cases"，值为8个案例对象的数组。
每个案例包含字段：
- "case_id": 如 "CASE-{batch_idx+1}-01"
- "domain": 领域分类
- "title": 案例标题
- "facts": 简要案情（100~150字）
- "dispute_focus": 争议焦点
- "holding": 裁判要旨/处理结果
- "legal_basis": 适用法条列表"""
            futs.append(ex.submit(run_and_save, base / "cases" / f"typical_cases_{batch_idx+1}.json", case_prompt, True))

        for f in concurrent.futures.as_completed(futs):
            print(f.result(), flush=True)

    # Write README.md
    readme = """# 律所法律服务智能体 — 本地知识库与数据目录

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
"""
    (base / "README.md").write_text(readme, encoding="utf-8")
    print("Knowledge base generation COMPLETE!")


if __name__ == "__main__":
    main()
