import json
import time
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.contract_graph import contract_review_graph
from app.auth import get_current_user
from app.config import settings
from app.database import get_db
from app.models import (
    AgentExecutionLog,
    ConsultationMessage,
    ConsultationSession,
    ContractReviewTask,
    ContractVersionLog,
    LegalDocumentRecord,
    SensitiveWordRule,
    User,
)
from app.rag.vector_store import kb_instance
from app.services.llm_client import ollama_chat

router = APIRouter(prefix="/api/client", tags=["客户咨询端"])


class ConsultReq(BaseModel):
    question: str
    session_id: Optional[int] = None
    domain: str = "综合"


class ContractTextReq(BaseModel):
    title: str
    contract_type: str = "通用合同"
    contract_text: str


class DocGenReq(BaseModel):
    doc_type: str
    facts: str


def _check_sensitive_words(text: str, db: Session):
    rules = db.query(SensitiveWordRule).filter(SensitiveWordRule.is_active == True).all()
    for r in rules:
        if r.word in text and r.action == "block":
            raise HTTPException(status_code=400, detail=f"输入内容触发安全风控拦截词：{r.category}")


@router.post("/consult")
async def smart_consult(
    req: ConsultReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_sensitive_words(req.question, db)
    t0 = time.time()

    if req.session_id:
        session = db.query(ConsultationSession).filter(ConsultationSession.id == req.session_id).first()
        if not session or session.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="咨询会话不存在")
    else:
        session = ConsultationSession(user_id=current_user.id, title=req.question[:24], domain=req.domain)
        db.add(session)
        db.commit()
        db.refresh(session)

    db.add(ConsultationMessage(session_id=session.id, role="user", content=req.question))

    # RAG retrieval: laws + cases
    law_hits = kb_instance.search(req.question, category="laws", top_k=3)
    case_hits = kb_instance.search(req.question, category="cases", top_k=2)

    context_str = "\n\n".join(
        f"[{h['source']} {h['article_no']}]\n{h['content']}" for h in law_hits
    )
    system_prompt = (
        "你是专业、严谨的中国执业律师助手。请严格依据【参考法条】回答用户法律咨询，"
        "必须准确标注法条名称与条号；若参考资料不足以支撑结论，请明确告知需补充的事实与材料，严禁编造法条。"
    )
    try:
        answer = await ollama_chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"【参考法条】\n{context_str}\n\n【客户咨询】\n{req.question}"},
            ]
        )
        status = "success"
    except Exception as e:
        answer = (
            f"（本地 Ollama 模型暂未连接，已为您检索到以下权威法条原文供参考：\n\n{context_str}\n\n"
            f"请启动本地 Ollama 服务后获取完整智能分析。错误详情：{str(e)[:100]}）"
        )
        status = "ollama_offline_fallback"

    msg = ConsultationMessage(
        session_id=session.id,
        role="assistant",
        content=answer,
        cited_articles_json=json.dumps(law_hits, ensure_ascii=False),
        similar_cases_json=json.dumps(case_hits, ensure_ascii=False),
    )
    db.add(msg)
    db.add(
        AgentExecutionLog(
            session_id=session.id,
            workflow_name="rag_qa",
            node_name="RAG法条检索与生成",
            input_summary=req.question[:120],
            output_summary=answer[:150],
            duration_ms=int((time.time() - t0) * 1000),
            status=status,
        )
    )
    db.commit()

    return {
        "session_id": session.id,
        "answer": answer,
        "cited_articles": law_hits,
        "similar_cases": case_hits,
    }


@router.get("/consult/sessions")
def list_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    sessions = (
        db.query(ConsultationSession)
        .filter(ConsultationSession.user_id == current_user.id)
        .order_by(ConsultationSession.created_at.desc())
        .all()
    )
    return [{"id": s.id, "title": s.title, "domain": s.domain, "created_at": s.created_at} for s in sessions]


@router.post("/contracts/review")
async def review_contract_text(
    req: ContractTextReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_sensitive_words(req.contract_text, db)
    init_state = {
        "contract_type": req.contract_type,
        "contract_text": req.contract_text,
        "extracted_clauses": [],
        "risk_items": [],
        "suggestions": [],
        "final_report": {},
        "node_logs": [],
        "review_rounds": 0,
    }
    result = await contract_review_graph.ainvoke(init_state)
    report = result.get("final_report", {})
    ai_draft = json.dumps(report, ensure_ascii=False, indent=2)

    task = ContractReviewTask(
        client_id=current_user.id,
        title=req.title,
        contract_type=req.contract_type,
        original_text=req.contract_text,
        ai_report_json=ai_draft,
        ai_draft_text=ai_draft,
        status="ai_reviewed",
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    db.add(
        ContractVersionLog(
            task_id=task.id,
            editor_id=current_user.id,
            editor_role="agent",
            version_label="AI初审稿",
            content_snapshot=ai_draft,
            change_note="LangGraph 合同审查智能体自动生成初审报告",
        )
    )
    for nl in result.get("node_logs", []):
        db.add(
            AgentExecutionLog(
                task_id=task.id,
                workflow_name="contract_review",
                node_name=nl["node_name"],
                input_summary=nl["input_summary"],
                output_summary=nl["output_summary"],
                duration_ms=nl["duration_ms"],
                status=nl["status"],
            )
        )
    db.commit()

    return {"task_id": task.id, "status": task.status, "report": report, "node_logs": result.get("node_logs", [])}


@router.get("/contracts")
def my_contracts(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    tasks = (
        db.query(ContractReviewTask)
        .filter(ContractReviewTask.client_id == current_user.id)
        .order_by(ContractReviewTask.created_at.desc())
        .all()
    )
    return [
        {
            "id": t.id,
            "title": t.title,
            "contract_type": t.contract_type,
            "status": t.status,
            "created_at": t.created_at,
            "has_lawyer_final": bool(t.lawyer_final_text),
        }
        for t in tasks
    ]


@router.get("/documents/templates")
def list_doc_templates():
    doc_dir = settings.KB_DIR / "documents"
    items = []
    if doc_dir.exists():
        for p in sorted(doc_dir.glob("*.md")):
            items.append({"name": p.stem, "filename": p.name, "preview": p.read_text(encoding="utf-8")[:500]})
    return items


@router.post("/documents/generate")
async def generate_document(
    req: DocGenReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_sensitive_words(req.facts, db)
    template_path = settings.KB_DIR / "documents" / f"{req.doc_type}.md"
    template_hint = template_path.read_text(encoding="utf-8")[:1500] if template_path.exists() else ""

    try:
        content = await ollama_chat(
            messages=[
                {
                    "role": "system",
                    "content": "你是专业法律文书起草助手。请根据当事人提供的案件事实与模板格式生成规范的法律文书初稿，并在文末附上需准备的证据材料清单。",
                },
                {
                    "role": "user",
                    "content": f"【文书类型】{req.doc_type}\n【参考模板结构】\n{template_hint}\n\n【当事人案情与诉求】\n{req.facts}",
                },
            ]
        )
    except Exception:
        content = f"【{req.doc_type}（模板填充版）】\n\n当事人信息与事实：\n{req.facts}\n\n---\n{template_hint}"

    rec = LegalDocumentRecord(
        user_id=current_user.id,
        doc_type=req.doc_type,
        form_data_json=json.dumps({"facts": req.facts}, ensure_ascii=False),
        generated_content=content,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "doc_type": rec.doc_type, "content": content}
