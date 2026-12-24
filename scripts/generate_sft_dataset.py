"""
Legal SFT Dataset Generator via Volcengine Ark API.
Generates 4 task types aligned with the Law Firm Legal Service Agent thesis:
1. rag_qa: Legal consultation with strict statutory citation & anti-hallucination refusal.
2. contract_risk_json: LangGraph clause extraction & risk identification (strict JSON).
3. contract_rewrite: LangGraph risky clause revision & legal rationale.
4. legal_document: Legal document drafting (complaints, lawyer letters, arbitration apps, etc.).

Output: Alpaca/ShareGPT-compatible JSONL + LLaMA-Factory dataset_info.json in data/sft/.
"""
import argparse
import concurrent.futures
import json
import os
import random
import re
import threading
import time
from pathlib import Path
import requests

BASE_URL = "https://ark.cn-beijing.volces.com/api/v3/chat/completions"

DOMAINS = [
    "劳动纠纷（试用期、违法解除、未签合同双倍工资、加班费、社保、竞业限制、工伤、经济补偿金N+1）",
    "婚姻家事（协议/诉讼离婚、夫妻共同财产与债务、子女抚养权与抚养费、彩礼返还、遗嘱与法定继承）",
    "民间借贷（借条效力、LPR四倍利率上限、砍头息、保证担保责任、诉讼时效、夫妻共同债务认定）",
    "房屋租赁与买卖（押金退还、转租、提前解约违约金、买卖不破租赁、定金与订金、房屋质量瑕疵）",
    "合同与商事服务（委托开发、服务外包、买卖供货、保密条款、违约金调整、管辖权与不可抗力）",
    "交通事故与人身损害（责任认定、医疗费/误工费/护理费/残疾赔偿金、交强险与商业三者险赔付顺序）",
    "公司股权与合伙纠纷（股东出资责任、股权转让优先购买权、退伙清算、法人人格否认、对赌协议）",
    "消费者权益与网络消费（七天无理由退货、欺诈退一赔三、预付卡跑路、格式条款无效认定）",
    "知识产权与不正当竞争（商标侵权、著作权侵权、商业秘密泄露、竞业协议与保密协议违约）",
    "物业服务与邻里侵权（物业费拒交抗辩、漏水渗水赔偿、高空抛物责任、公共收益归属）",
    "建设工程与装修纠纷（工程款结算、工期延误、质量保修期、实际施工人权利、装修增项争议）",
    "担保物权与债权实现（抵押权登记与效力、保证期间与诉讼时效、一般保证与连带责任保证）",
]

CONTRACT_TYPES = [
    "劳动合同",
    "民间借贷（借款）合同",
    "房屋租赁合同",
    "商品买卖/供货合同",
    "技术服务/委托开发协议",
    "股权转让/合伙协议",
    "保密与竞业限制协议",
    "装修/建设工程施工合同",
]

DOC_TYPES = [
    "民事起诉状（民间借贷纠纷）",
    "民事起诉状（离婚纠纷）",
    "民事起诉状（交通事故人身损害赔偿）",
    "民事答辩状",
    "民事上诉状",
    "劳动争议仲裁申请书",
    "工伤认定申请书",
    "律师函（催收货款/借款）",
    "律师函（违约及解除合同通知）",
    "离婚协议书",
    "解除劳动关系通知书",
    "民间借贷标准借条与还款协议",
    "授权委托书（诉讼与仲裁）",
]

SYSTEM_PROMPTS = {
    "rag_qa": "你是专业、严谨的中国执业律师助手。请严格依据【参考法条/案例】回答用户的法律咨询，必须准确标注法条名称与条文序号；若参考资料不足以支撑结论，请明确说明缺口，严禁编造法条。",
    "contract_risk_json": "你是律所合同初审智能体。请对输入的合同文本进行条款提取与风险识别，并严格以合法 JSON 格式输出审查结果，不要输出多余解释。",
    "contract_rewrite": "你是律所合同审查律师助手。请针对存在风险的合同条款，结合相关法律规定给出公平、可落地的修改后条款及修改理由。",
    "legal_document": "你是专业法律文书起草助手。请根据当事人提供的案件事实与诉求，生成格式规范、要素齐全、用语严谨的法律文书初稿，并在文末提示需补充核实的证据材料。",
}

lock = threading.Lock()


def call_ark(api_key: str, model: str, messages: list, temperature: float = 0.7, max_tokens: int = 2048) -> str:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
    }
    for attempt in range(3):
        try:
            resp = requests.post(BASE_URL, headers=headers, json=payload, timeout=60)
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
            if resp.status_code in (429, 500, 502, 503):
                time.sleep(2 * (attempt + 1))
                continue
            raise RuntimeError(f"Ark API {resp.status_code}: {resp.text[:200]}")
        except Exception as e:
            if attempt == 2:
                raise
            time.sleep(2)
    return ""


def extract_json_block(text: str):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        text = m.group(1).strip()
    return json.loads(text)


def gen_rag_qa(api_key: str, model: str, idx: int) -> dict | None:
    domain = random.choice(DOMAINS)
    is_refusal = (idx % 7 == 0)  # ~14% boundary/insufficient-context samples
    if is_refusal:
        prompt = f"""请构造1条“RAG参考资料不足/边界拒答”的中国法律咨询训练样本，领域：{domain}。
要求返回一个严格JSON对象，包含以下字段：
- "context": 2条真实存在的中国现行法条原文（例如《民法典》或《劳动合同法》条文），但故意与下面用户提问的关键争议点不匹配或缺少关键事实条件。
- "question": 1个具体的用户日常法律咨询问题（口语化、有具体数字或情景）。
- "answer": 严谨的律师回复：明确指出当前检索到的法条尚不足以直接回答该核心问题（或需补充哪些关键事实/证据、应检索哪类专门规定），不编造不存在的法条。
仅输出合法JSON。"""
    else:
        prompt = f"""请构造1条高质量的中国法律RAG问答训练样本，领域：{domain}。
要求返回一个严格JSON对象，包含以下字段：
- "context": 2~3条真实、准确的中国现行有效法律条文原文（含完整法律名称和准确条号，如《中华人民共和国民法典》第xxx条、《中华人民共和国劳动合同法》第xxx条等）。
- "question": 1个真实感强的客户法律咨询问题（口语化、包含具体时间/金额/情形）。
- "answer": 结构化的专业律师回答，必须包含：【结论建议】、【法条依据】（严格引用context中的法条名称与条号并简要释义）、【维权/操作指引】。
仅输出合法JSON。"""

    raw = call_ark(api_key, model, [{"role": "user", "content": prompt}], temperature=0.8)
    obj = extract_json_block(raw)
    if not all(k in obj and isinstance(obj[k], str) and len(obj[k].strip()) > 10 for k in ("context", "question", "answer")):
        return None
    return {
        "task_type": "rag_qa",
        "system": SYSTEM_PROMPTS["rag_qa"],
        "instruction": f"【参考法条/案例】\n{obj['context'].strip()}\n\n【客户咨询】\n{obj['question'].strip()}",
        "input": "",
        "output": obj["answer"].strip(),
    }


def gen_contract_risk_json(api_key: str, model: str, idx: int) -> dict | None:
    ctype = random.choice(CONTRACT_TYPES)
    prompt = f"""请构造1条中国律所合同初审训练样本，合同类型：{ctype}。
要求返回一个严格JSON对象，包含两个字段：
1. "contract_text": 一段300~500字的合同节选（包含3~4个核心条款，其中既有正常条款，也刻意埋入1~2个常见法律风险或违法/显失公平条款，如过高违约金、单方任意解除权、管辖权陷阱、违法试用期、超标利息等）。
2. "review_result": 一个JSON对象，格式严格如下：
{{
  "clauses": [
    {{
      "clause_summary": "条款主题（如试用期约定）",
      "clause_text": "合同原文摘录",
      "risk_level": "高|中|低|无",
      "risk_type": "风险分类（无风险填无）",
      "risk_reason": "具体风险分析",
      "legal_basis": "依据的中国现行法律及具体条号",
      "suggestion": "修改或应对建议"
    }}
  ]
}}
仅输出合法JSON。"""

    raw = call_ark(api_key, model, [{"role": "user", "content": prompt}], temperature=0.75)
    obj = extract_json_block(raw)
    contract_text = obj.get("contract_text", "").strip()
    review_result = obj.get("review_result", {})
    clauses = review_result.get("clauses", [])
    if len(contract_text) < 80 or not isinstance(clauses, list) or len(clauses) < 2:
        return None
    for c in clauses:
        if not isinstance(c, dict):
            return None
        if not all(k in c for k in ("clause_summary", "clause_text", "risk_level", "risk_reason", "legal_basis", "suggestion")):
            return None
        if c["risk_level"] not in ("高", "中", "低", "无"):
            return None
    return {
        "task_type": "contract_risk_json",
        "system": SYSTEM_PROMPTS["contract_risk_json"],
        "instruction": f"请审查以下【{ctype}】节选，提取关键条款并识别法律风险，按规定 JSON 格式输出：\n\n{contract_text}",
        "input": "",
        "output": json.dumps(review_result, ensure_ascii=False, indent=2),
    }


def gen_contract_rewrite(api_key: str, model: str, idx: int) -> dict | None:
    ctype = random.choice(CONTRACT_TYPES)
    prompt = f"""请构造1条中国合同条款修改建议训练样本，合同类型：{ctype}。
要求返回一个严格JSON对象，包含以下字段：
- "original_clause": 1条存在明显法律风险或权利义务失衡的合同条款原文。
- "risk_note": 简述该条款的核心风险点及立场（如代表劳动者/借出方/承租方或寻求双方平衡）。
- "revised_output": 专业律师给出的修改方案，包含【修改后条款】和【修改理由与法条依据】两部分。
仅输出合法JSON。"""

    raw = call_ark(api_key, model, [{"role": "user", "content": prompt}], temperature=0.75)
    obj = extract_json_block(raw)
    if not all(k in obj and isinstance(obj[k], str) and len(obj[k].strip()) > 15 for k in ("original_clause", "risk_note", "revised_output")):
        return None
    return {
        "task_type": "contract_rewrite",
        "system": SYSTEM_PROMPTS["contract_rewrite"],
        "instruction": f"【合同类型】{ctype}\n【原条款】{obj['original_clause'].strip()}\n【风险提示】{obj['risk_note'].strip()}\n请给出修改后的规范条款及理由。",
        "input": "",
        "output": obj["revised_output"].strip(),
    }


def gen_legal_document(api_key: str, model: str, idx: int) -> dict | None:
    dtype = random.choice(DOC_TYPES)
    prompt = f"""请构造1条中国常见法律文书起草训练样本，文书类型：{dtype}。
要求返回一个严格JSON对象，包含以下字段：
- "facts": 当事人提供的结构化案情与诉求信息（虚构但符合真实逻辑的姓名、日期、金额、经过、核心诉求）。
- "document": 一份完整、格式规范的{dtype}初稿（含标题、当事人信息栏、请求事项/正文、事实与理由、落款及文末需补充的证据清单提示）。
仅输出合法JSON。"""

    raw = call_ark(api_key, model, [{"role": "user", "content": prompt}], temperature=0.75, max_tokens=2500)
    obj = extract_json_block(raw)
    if not all(k in obj and isinstance(obj[k], str) and len(obj[k].strip()) > 40 for k in ("facts", "document")):
        return None
    return {
        "task_type": "legal_document",
        "system": SYSTEM_PROMPTS["legal_document"],
        "instruction": f"请根据以下信息起草一份【{dtype}】：\n\n{obj['facts'].strip()}",
        "input": "",
        "output": obj["document"].strip(),
    }


TASK_GENERATORS = [
    ("rag_qa", gen_rag_qa, 0.35),
    ("contract_risk_json", gen_contract_risk_json, 0.30),
    ("contract_rewrite", gen_contract_rewrite, 0.20),
    ("legal_document", gen_legal_document, 0.15),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--total", type=int, default=400)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out-dir", default="data/sft")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    all_path = out_dir / "legal_sft_all.jsonl"

    existing = 0
    if all_path.exists():
        with all_path.open("r", encoding="utf-8") as f:
            existing = sum(1 for _ in f)
    print(f"Existing samples: {existing}, target total: {args.total}")

    tasks = []
    for i in range(existing, args.total):
        r = random.random()
        cum = 0.0
        chosen = TASK_GENERATORS[0]
        for t in TASK_GENERATORS:
            cum += t[2]
            if r <= cum:
                chosen = t
                break
        model = "deepseek-v4-1-flash-261214" if chosen[0] == "contract_risk_json" else "doubao-seed-2-2-turbo-261215"
        tasks.append((i, chosen[0], chosen[1], model))

    success = 0
    failed = 0

    def worker(item):
        idx, tname, fn, model = item
        try:
            res = fn(args.api_key, model, idx)
            if res is None:
                return None
            return res
        except Exception as e:
            return ("ERR", tname, str(e)[:120])

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(worker, tasks):
            if res is None or (isinstance(res, tuple) and res[0] == "ERR"):
                failed += 1
                if isinstance(res, tuple):
                    print(f"[WARN] {res[1]}: {res[2]}")
                continue
            with lock:
                with all_path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(res, ensure_ascii=False) + "\n")
                success += 1
                if (success + existing) % 20 == 0:
                    print(f"[PROGRESS] total={success + existing}/{args.total} (new={success}, failed={failed})", flush=True)

    # Split train / val (90% / 10%)
    rows = []
    with all_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    random.shuffle(rows)
    split_idx = max(1, int(len(rows) * 0.9))
    train_rows = rows[:split_idx]
    val_rows = rows[split_idx:]

    for fname, subset in [("legal_sft_train.jsonl", train_rows), ("legal_sft_val.jsonl", val_rows)]:
        with (out_dir / fname).open("w", encoding="utf-8") as f:
            for r in subset:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    dataset_info = {
        "legal_sft_train": {
            "file_name": "legal_sft_train.jsonl",
            "columns": {
                "prompt": "instruction",
                "query": "input",
                "response": "output",
                "system": "system",
            },
        },
        "legal_sft_val": {
            "file_name": "legal_sft_val.jsonl",
            "columns": {
                "prompt": "instruction",
                "query": "input",
                "response": "output",
                "system": "system",
            },
        },
    }
    with (out_dir / "dataset_info.json").open("w", encoding="utf-8") as f:
        json.dump(dataset_info, f, ensure_ascii=False, indent=2)

    print(f"DONE! Total={len(rows)}, train={len(train_rows)}, val={len(val_rows)}, failed={failed}")


if __name__ == "__main__":
    main()
