import json
import time
from typing import Any, Dict, List, TypedDict

from langgraph.graph import END, StateGraph

from app.config import settings
from app.services.llm_client import extract_json_safe, ollama_chat


class ContractReviewState(TypedDict):
    contract_type: str
    contract_text: str
    extracted_clauses: List[Dict[str, str]]
    risk_items: List[Dict[str, Any]]
    suggestions: List[Dict[str, Any]]
    final_report: Dict[str, Any]
    node_logs: List[Dict[str, Any]]
    review_rounds: int


def _load_risk_rules() -> List[Dict[str, Any]]:
    rules_path = settings.KB_DIR / "contracts" / "常见合同风险条款审查清单.json"
    if not rules_path.exists():
        return []
    try:
        data = json.loads(rules_path.read_text(encoding="utf-8"))
        return data.get("risk_rules", [])
    except Exception:
        return []


async def node_extract_clauses(state: ContractReviewState) -> Dict[str, Any]:
    t0 = time.time()
    text = state["contract_text"]
    clauses: List[Dict[str, str]] = []
    metrics = {}

    try:
        raw = await ollama_chat(
            messages=[
                {
                    "role": "system",
                    "content": "你是合同条款提取智能体。请从合同文本中提取核心条款，输出严格JSON：{\"clauses\": [{\"clause_summary\": \"...\", \"clause_text\": \"...\"}]}",
                },
                {"role": "user", "content": f"合同类型：{state['contract_type']}\n\n{text[:3000]}"},
            ],
            json_mode=True, metrics=metrics,
        )
        parsed = extract_json_safe(raw)
        raw_clauses = parsed.get("clauses", [])
        if isinstance(raw_clauses, list) and raw_clauses:
            clauses = [
                {
                    "clause_summary": str(c.get("clause_summary", f"条款 {i+1}")),
                    "clause_text": str(c.get("clause_text", "")),
                }
                for i, c in enumerate(raw_clauses)
                if isinstance(c, dict) and c.get("clause_text")
            ]
        status = "success" if clauses else "fallback_empty"
    except Exception:
        status = "fallback_rule"

    if not clauses:
        paras = [p.strip() for p in text.replace("。", "。\n").split("\n") if len(p.strip()) >= 12]
        clauses = [{"clause_summary": f"条款 {i+1}", "clause_text": p} for i, p in enumerate(paras[:12])]

    duration_ms = int((time.time() - t0) * 1000)
    logs = list(state.get("node_logs", []))
    logs.append({
        "node_name": "条款提取(extract_clauses)",
        "metrics": metrics,
        "input_summary": f"合同长度 {len(text)} 字",
        "output_summary": f"提取核心条款 {len(clauses)} 条",
        "duration_ms": duration_ms,
        "status": status,
    })
    return {"extracted_clauses": clauses, "node_logs": logs}


async def node_identify_risks(state: ContractReviewState) -> Dict[str, Any]:
    t0 = time.time()
    rules = _load_risk_rules()
    clauses = state.get("extracted_clauses", [])
    risk_items: List[Dict[str, Any]] = []

    # 1. Local deterministic risk rule matching
    for c in clauses:
        ctext = c.get("clause_text", "")
        for rule in rules:
            patterns = rule.get("trigger_patterns", [])
            if any(kw in ctext for kw in patterns):
                risk_items.append({
                    "clause_summary": c.get("clause_summary", ""),
                    "clause_text": ctext,
                    "risk_level": rule.get("risk_level", "中"),
                    "risk_type": rule.get("risk_name", "规则命中风险"),
                    "risk_reason": f"触发风险规则 [{rule.get('rule_id', '')}]：{rule.get('risk_name', '')}",
                    "legal_basis": rule.get("legal_basis", ""),
                    "rule_suggestion": rule.get("standard_suggestion", ""),
                })

    # 2. LLM deep risk identification using the exact trained prompt format on contract_text
    status = "success"
    metrics = {}
    try:
        raw = await ollama_chat(
            messages=[
                {
                    "role": "system",
                    "content": "你是律所合同初审智能体。请对输入的合同文本进行条款提取与风险识别，并严格以合法 JSON 格式输出审查结果，不要输出多余解释。",
                },
                {
                    "role": "user",
                    "content": f"请审查以下【{state['contract_type']}】节选，提取关键条款并识别法律风险，按规定 JSON 格式输出：\n\n{state['contract_text'][:3000]}",
                },
            ],
            json_mode=True, metrics=metrics,
        )
        parsed = extract_json_safe(raw)
        llm_items = parsed.get("clauses") or parsed.get("risks") or []
        existing_texts = {r["clause_text"] for r in risk_items}
        for lr in llm_items:
            if not isinstance(lr, dict):
                continue
            level = str(lr.get("risk_level", "中")).strip()
            if level in ("无", "无风险", "none", ""):
                continue
            ctext = str(lr.get("clause_text", ""))
            if ctext and ctext in existing_texts:
                continue
            risk_items.append({
                "clause_summary": lr.get("clause_summary", "风险条款"),
                "clause_text": ctext,
                "risk_level": level if level in ("高", "中", "低") else "中",
                "risk_type": lr.get("risk_type", "法律合规风险"),
                "risk_reason": lr.get("risk_reason", ""),
                "legal_basis": lr.get("legal_basis", ""),
                "rule_suggestion": lr.get("suggestion", ""),
            })
            if ctext:
                existing_texts.add(ctext)
    except Exception:
        status = "rule_only_fallback"

    duration_ms = int((time.time() - t0) * 1000)
    logs = list(state.get("node_logs", []))
    logs.append({
        "node_name": "风险识别(identify_risks)",
        "rule_count": len(rules),
        "metrics": metrics,
        "input_summary": f"待比对条款 {len(clauses)} 条，规则库 {len(rules)} 条",
        "output_summary": f"识别风险条款 {len(risk_items)} 项",
        "duration_ms": duration_ms,
        "status": status,
    })
    return {"risk_items": risk_items, "node_logs": logs, "review_rounds": state.get("review_rounds", 0) + 1}


def route_has_risks(state: ContractReviewState) -> str:
    if state.get("risk_items"):
        return "generate_suggestions"
    return "compile_report"


async def node_generate_suggestions(state: ContractReviewState) -> Dict[str, Any]:
    t0 = time.time()
    risk_items = state.get("risk_items", [])
    suggestions: List[Dict[str, Any]] = []
    metrics = {}
    status = "success"

    try:
        raw = await ollama_chat(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是律所合同修改律师助手。请针对每项风险条款给出可落地的修改后条款和理由，严格输出JSON："
                        "{\"suggestions\": [{\"clause_summary\": \"...\", \"revised_clause\": \"...\", \"rationale\": \"...\"}]}"
                    ),
                },
                {"role": "user", "content": json.dumps(risk_items, ensure_ascii=False)},
            ],
            json_mode=True, metrics=metrics,
        )
        suggestions = extract_json_safe(raw).get("suggestions", [])
    except Exception:
        status = "rule_only_fallback"

    if not suggestions:
        if status == "success":
            status = "fallback_empty"
        for r in risk_items:
            suggestions.append({
                "clause_summary": r.get("clause_summary", ""),
                "revised_clause": r.get("rule_suggestion") or "建议根据对应法条重新协商平衡双方权利义务。",
                "rationale": r.get("legal_basis") or "依据相关法律法规及公平原则调整。",
            })

    duration_ms = int((time.time() - t0) * 1000)
    logs = list(state.get("node_logs", []))
    logs.append({
        "node_name": "修改建议生成(generate_suggestions)",
        "metrics": metrics,
        "input_summary": f"风险项 {len(risk_items)} 项",
        "output_summary": f"生成修改建议 {len(suggestions)} 条",
        "duration_ms": duration_ms,
        "status": status,
    })
    return {"suggestions": suggestions, "node_logs": logs}


async def node_compile_report(state: ContractReviewState) -> Dict[str, Any]:
    t0 = time.time()
    risks = state.get("risk_items", [])
    high_cnt = sum(1 for r in risks if r.get("risk_level") == "高")
    med_cnt = sum(1 for r in risks if r.get("risk_level") == "中")

    report = {
        "contract_type": state["contract_type"],
        "total_clauses": len(state.get("extracted_clauses", [])),
        "total_risks": len(risks),
        "high_risks": high_cnt,
        "medium_risks": med_cnt,
        "overall_assessment": "建议重点修改高风险条款后再签署" if high_cnt > 0 else ("存在部分中低风险需关注" if risks else "未发现明显高风险条款"),
        "risk_items": risks,
        "suggestions": state.get("suggestions", []),
    }
    duration_ms = int((time.time() - t0) * 1000)
    logs = list(state.get("node_logs", []))
    logs.append({
        "node_name": "初审报告生成(compile_report)",
        "input_summary": f"汇总 {len(risks)} 项风险",
        "output_summary": report["overall_assessment"],
        "duration_ms": duration_ms,
        "status": "success",
    })
    return {"final_report": report, "node_logs": logs}


def build_contract_review_graph():
    graph = StateGraph(ContractReviewState)
    graph.add_node("extract_clauses", node_extract_clauses)
    graph.add_node("identify_risks", node_identify_risks)
    graph.add_node("generate_suggestions", node_generate_suggestions)
    graph.add_node("compile_report", node_compile_report)

    graph.set_entry_point("extract_clauses")
    graph.add_edge("extract_clauses", "identify_risks")
    graph.add_conditional_edges(
        "identify_risks",
        route_has_risks,
        {
            "generate_suggestions": "generate_suggestions",
            "compile_report": "compile_report",
        },
    )
    graph.add_edge("generate_suggestions", "compile_report")
    graph.add_edge("compile_report", END)
    return graph.compile()


contract_review_graph = build_contract_review_graph()
