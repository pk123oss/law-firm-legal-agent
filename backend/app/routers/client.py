import io
import json
import time
from typing import Optional
from docx import Document as DocxDocument
import fitz  # PyMuPDF
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.contract_graph import contract_review_graph
from app.auth import get_current_user
from app.config import settings
from app.database import SessionLocal, get_db
from app.models import (
    AgentExecutionLog,
    ConsultationMessage,
    ConsultationSession,
    ContractReviewTask,
    ContractVersionLog,
    LegalDocumentRecord,
    User,
)
from app.rag.vector_store import embed_text_chinese, kb_instance
from app.routers.common import check_sensitive_words as _check_sensitive_words, sse as _sse
from app.services.llm_client import ollama_chat, ollama_chat_stream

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


def _extract_file_text(filename: str, raw_bytes: bytes) -> str:
    lower = filename.lower()
    if lower.endswith((".txt", ".md")):
        for enc in ("utf-8", "gbk", "gb18030"):
            try:
                return raw_bytes.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw_bytes.decode("utf-8", errors="replace")
    if lower.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(raw_bytes))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    if lower.endswith(".pdf"):
        pdf = fitz.open(stream=raw_bytes, filetype="pdf")
        return "\n".join(page.get_text() for page in pdf)
    raise HTTPException(status_code=400, detail="仅支持上传 .txt / .md / .docx / .pdf 格式合同")


def _save_contract_result(title: str, contract_type: str, contract_text: str, result: dict, db: Session, user_id: int):
    report = result.get("final_report", {})
    ai_draft = json.dumps(report, ensure_ascii=False, indent=2)

    task = ContractReviewTask(
        client_id=user_id,
        title=title,
        contract_type=contract_type,
        original_text=contract_text,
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
            editor_id=user_id,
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


async def _run_and_save_contract_review(title: str, contract_type: str, contract_text: str, db: Session, user: User):
    init_state = {
        "contract_type": contract_type,
        "contract_text": contract_text,
        "extracted_clauses": [],
        "risk_items": [],
        "suggestions": [],
        "final_report": {},
        "node_logs": [],
        "review_rounds": 0,
    }
    result = await contract_review_graph.ainvoke(init_state)
    return _save_contract_result(title, contract_type, contract_text, result, db, user.id)


def _prepare_consult(req: ConsultReq, db: Session, current_user: User, preview: bool = False):
    _check_sensitive_words(req.question, db)
    history_msgs = []
    if preview:
        session = None
    elif req.session_id:
        session = db.query(ConsultationSession).filter(ConsultationSession.id == req.session_id).first()
        if not session or session.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="咨询会话不存在")
        prev = (
            db.query(ConsultationMessage)
            .filter(ConsultationMessage.session_id == session.id)
            .order_by(ConsultationMessage.created_at.desc())
            .limit(6)
            .all()
        )
        history_msgs = [{"role": m.role, "content": m.content} for m in reversed(prev)]
    else:
        session = ConsultationSession(user_id=current_user.id, title=req.question[:24], domain=req.domain)
        db.add(session)
        db.commit()
        db.refresh(session)

    if session:
        db.add(ConsultationMessage(session_id=session.id, role="user", content=req.question))
        db.commit()

    start = time.perf_counter()
    query_vector = embed_text_chinese(req.question)
    law_hits = kb_instance.search(req.question, category="laws", top_k=3, query_vector=query_vector)
    case_hits = kb_instance.search(req.question, category="cases", top_k=2, query_vector=query_vector)
    retrieval_ms = round((time.perf_counter() - start) * 1000, 1)
    context_str = "\n\n".join(f"[{h['source']} {h['article_no']}]\n{h['content']}" for h in law_hits)
    system_prompt = (
        "你是专业、严谨的中国执业律师助手。请严格依据【参考法条】回答用户法律咨询，"
        "必须准确标注法条名称与条号；若参考资料不足以支撑结论，请明确告知需补充的事实与材料，严禁编造法条。"
    )
    llm_messages = [{"role": "system", "content": system_prompt}] + history_msgs + [
        {"role": "user", "content": f"【参考法条】\n{context_str}\n\n【客户咨询】\n{req.question}"}
    ]
    trace = {
        "model": settings.OLLAMA_MODEL, "input_chars": len(req.question),
        "history_messages": len(history_msgs), "context_chars": len(context_str),
        "retrieval_ms": retrieval_ms, "vector": [round(x, 5) for x in query_vector],
    }
    return session.id if session else None, law_hits, case_hits, context_str, llm_messages, trace


@router.post("/consult")
async def smart_consult(
    req: ConsultReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    t0 = time.time()
    session_id, law_hits, case_hits, context_str, llm_messages, _ = _prepare_consult(req, db, current_user)
    try:
        answer = await ollama_chat(messages=llm_messages)
        status = "success"
    except Exception as e:
        answer = (
            f"（本地 Ollama 模型暂未连接，已为您检索到以下权威法条原文供参考：\n\n{context_str}\n\n"
            f"请启动本地 Ollama 服务后获取完整智能分析。错误详情：{str(e)[:100]}）"
        )
        status = "ollama_offline_fallback"

    db.add(
        ConsultationMessage(
            session_id=session_id,
            role="assistant",
            content=answer,
            cited_articles_json=json.dumps(law_hits, ensure_ascii=False),
            similar_cases_json=json.dumps(case_hits, ensure_ascii=False),
        )
    )
    db.add(
        AgentExecutionLog(
            session_id=session_id,
            workflow_name="rag_qa",
            node_name="RAG法条检索与生成",
            input_summary=req.question[:120],
            output_summary=answer[:150],
            duration_ms=int((time.time() - t0) * 1000),
            status=status,
        )
    )
    db.commit()
    return {"session_id": session_id, "answer": answer, "cited_articles": law_hits, "similar_cases": case_hits}


@router.post("/consult/stream")
async def smart_consult_stream(
    req: ConsultReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return _consult_stream_response(req, db, current_user, preview=False)


@router.post("/consult/preview")
async def preview_consult_stream(
    req: ConsultReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Use the same retrieval, safety checks and generation without opening a session."""
    return _consult_stream_response(req, db, current_user, preview=True)


def _consult_stream_response(req: ConsultReq, db: Session, current_user: User, *, preview: bool):
    t0 = time.perf_counter()
    session_id, law_hits, case_hits, _, llm_messages, trace = _prepare_consult(
        req, db, current_user, preview=preview
    )

    async def event_gen():
        yield _sse({"type": "references", "session_id": session_id, "cited_articles": law_hits,
                    "similar_cases": case_hits, "trace": trace})
        chunks = []
        metrics = {}
        status = "success"
        try:
            async for delta in ollama_chat_stream(messages=llm_messages, metrics=metrics):
                if not chunks:
                    metrics["first_text_ms"] = round((time.perf_counter() - t0) * 1000)
                chunks.append(delta)
                yield _sse({"type": "delta", "content": delta})
        except Exception as e:
            status = "ollama_offline_fallback"
            fallback = f"\n（本地 Ollama 连接异常：{str(e)[:120]}，已展示检索法条原文供参考。）"
            chunks.append(fallback)
            yield _sse({"type": "delta", "content": fallback, "fallback": True})

        elapsed = round((time.perf_counter() - t0) * 1000)
        done = _sse({"type": "done", "status": status, "metrics": metrics, "elapsed_ms": elapsed})
        if preview:
            yield done
            return
        full_answer = "".join(chunks)
        with SessionLocal() as sdb:
            sdb.add(
                ConsultationMessage(
                    session_id=session_id,
                    role="assistant",
                    content=full_answer,
                    cited_articles_json=json.dumps(law_hits, ensure_ascii=False),
                    similar_cases_json=json.dumps(case_hits, ensure_ascii=False),
                )
            )
            sdb.add(
                AgentExecutionLog(
                    session_id=session_id,
                    workflow_name="rag_qa",
                    node_name="RAG法条检索与流式生成",
                    input_summary=req.question[:120],
                    output_summary=full_answer[:150],
                    duration_ms=elapsed,
                    status=status,
                )
            )
            sdb.commit()
        yield done

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.get("/consult/sessions")
def list_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    sessions = (
        db.query(ConsultationSession)
        .filter(ConsultationSession.user_id == current_user.id)
        .order_by(ConsultationSession.created_at.desc())
        .all()
    )
    return [{"id": s.id, "title": s.title, "domain": s.domain, "created_at": s.created_at} for s in sessions]


@router.get("/consult/sessions/{session_id}")
def get_session_messages(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = db.query(ConsultationSession).filter(ConsultationSession.id == session_id).first()
    if not session or session.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="咨询会话不存在")
    msgs = (
        db.query(ConsultationMessage)
        .filter(ConsultationMessage.session_id == session_id)
        .order_by(ConsultationMessage.created_at.asc())
        .all()
    )
    return {
        "id": session.id,
        "title": session.title,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "cited_articles": json.loads(m.cited_articles_json or "[]"),
                "similar_cases": json.loads(m.similar_cases_json or "[]"),
                "created_at": m.created_at,
            }
            for m in msgs
        ],
    }


@router.post("/contracts/review")
async def review_contract_text(
    req: ContractTextReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_sensitive_words(req.contract_text, db)
    return await _run_and_save_contract_review(req.title, req.contract_type, req.contract_text, db, current_user)


async def _stream_contract_graph(title: str, contract_type: str, contract_text: str, user_id: int):
    start = time.perf_counter()
    init_state = {
        "contract_type": contract_type,
        "contract_text": contract_text,
        "extracted_clauses": [],
        "risk_items": [],
        "suggestions": [],
        "final_report": {},
        "node_logs": [],
        "review_rounds": 0,
    }
    yield _sse({"type": "progress", "step": 0, "label": "已接收合同文本，启动 LangGraph 审查状态图...",
                "trace": {"model": settings.OLLAMA_MODEL, "input_chars": len(contract_text)}})

    merged_state = dict(init_state)
    async for event in contract_review_graph.astream(init_state):
        for node_key, node_out in event.items():
            merged_state.update(node_out)
            last_log = (node_out.get("node_logs") or [{}])[-1]
            step_map = {"extract_clauses": 1, "identify_risks": 2, "generate_suggestions": 3, "compile_report": 4}
            yield _sse({
                "type": "progress",
                "step": step_map.get(node_key, 1),
                "node": node_key,
                "log": last_log,
                "label": f"{last_log.get('node_name', node_key)} 完成：{last_log.get('output_summary', '')} ({last_log.get('duration_ms', 0)} ms)",
            })

    with SessionLocal() as sdb:
        saved = _save_contract_result(title, contract_type, contract_text, merged_state, sdb, user_id)
    yield _sse({"type": "done", "result": saved, "elapsed_ms": round((time.perf_counter() - start) * 1000)})


@router.post("/contracts/review/stream")
async def review_contract_stream(
    req: ContractTextReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _check_sensitive_words(req.contract_text, db)
    return StreamingResponse(
        _stream_contract_graph(req.title, req.contract_type, req.contract_text, current_user.id),
        media_type="text/event-stream",
    )


@router.post("/contracts/upload")
async def upload_and_review_contract(
    file: UploadFile = File(...),
    title: str = Form(""),
    contract_type: str = Form("通用合同"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    raw_bytes = await file.read()
    text = _extract_file_text(file.filename or "contract.txt", raw_bytes)
    if len(text.strip()) < 20:
        raise HTTPException(status_code=400, detail="上传文件提取的有效合同文本过短，请检查文件内容")
    _check_sensitive_words(text, db)
    final_title = title.strip() or (file.filename or "上传合同")
    return await _run_and_save_contract_review(final_title, contract_type, text, db, current_user)


@router.post("/contracts/upload/stream")
async def upload_and_review_contract_stream(
    file: UploadFile = File(...),
    title: str = Form(""),
    contract_type: str = Form("通用合同"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    raw_bytes = await file.read()
    text = _extract_file_text(file.filename or "contract.txt", raw_bytes)
    if len(text.strip()) < 20:
        raise HTTPException(status_code=400, detail="上传文件提取的有效合同文本过短，请检查文件内容")
    _check_sensitive_words(text, db)
    final_title = title.strip() or (file.filename or "上传合同")
    return StreamingResponse(
        _stream_contract_graph(final_title, contract_type, text, current_user.id),
        media_type="text/event-stream",
    )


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


@router.get("/contracts/{task_id}")
def get_my_contract_detail(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = db.query(ContractReviewTask).filter(ContractReviewTask.id == task_id).first()
    if not task or task.client_id != current_user.id:
        raise HTTPException(status_code=404, detail="合同审查记录不存在")
    return {
        "id": task.id,
        "title": task.title,
        "contract_type": task.contract_type,
        "status": task.status,
        "ai_report": json.loads(task.ai_report_json or "{}"),
        "lawyer_final_text": task.lawyer_final_text,
        "lawyer_comment": task.lawyer_comment,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


@router.get("/documents/templates")
def list_doc_templates():
    doc_dir = settings.KB_DIR / "documents"
    items = []
    if doc_dir.exists():
        for p in sorted(doc_dir.glob("*.md")):
            full = p.read_text(encoding="utf-8")
            checklist = ""
            if "## 第二部分" in full:
                checklist = "## 第二部分" + full.split("## 第二部分", 1)[1]
            items.append({
                "name": p.stem,
                "filename": p.name,
                "preview": full[:500],
                "checklist": checklist,
            })
    return items


@router.get("/documents/history")
def list_doc_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    recs = (
        db.query(LegalDocumentRecord)
        .filter(LegalDocumentRecord.user_id == current_user.id)
        .order_by(LegalDocumentRecord.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "doc_type": r.doc_type,
            "content": r.generated_content,
            "created_at": r.created_at,
        }
        for r in recs
    ]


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


@router.post("/documents/generate/stream")
async def generate_document_stream(
    req: DocGenReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    start = time.perf_counter()
    _check_sensitive_words(req.facts, db)
    template_path = settings.KB_DIR / "documents" / f"{req.doc_type}.md"
    template_hint = template_path.read_text(encoding="utf-8")[:1500] if template_path.exists() else ""
    msgs = [
        {
            "role": "system",
            "content": "你是专业法律文书起草助手。请根据当事人提供的案件事实与模板格式生成规范的法律文书初稿，并在文末附上需准备的证据材料清单。",
        },
        {
            "role": "user",
            "content": f"【文书类型】{req.doc_type}\n【参考模板结构】\n{template_hint}\n\n【当事人案情与诉求】\n{req.facts}",
        },
    ]

    async def event_gen():
        yield _sse({"type": "start", "trace": {"model": settings.OLLAMA_MODEL, "input_chars": len(req.facts),
                    "context_chars": len(template_hint), "template": req.doc_type}})
        chunks = []
        status = "success"
        metrics = {}
        try:
            async for delta in ollama_chat_stream(messages=msgs, metrics=metrics):
                if not chunks:
                    metrics["first_text_ms"] = round((time.perf_counter() - start) * 1000)
                chunks.append(delta)
                yield _sse({"type": "delta", "content": delta})
        except Exception:
            status = "template_fallback"
            fallback = f"【{req.doc_type}（模板填充版）】\n\n当事人信息与事实：\n{req.facts}\n\n---\n{template_hint}"
            chunks.append(fallback)
            yield _sse({"type": "delta", "content": fallback, "fallback": True})

        full_content = "".join(chunks)
        with SessionLocal() as sdb:
            rec = LegalDocumentRecord(
                user_id=current_user.id,
                doc_type=req.doc_type,
                form_data_json=json.dumps({"facts": req.facts}, ensure_ascii=False),
                generated_content=full_content,
            )
            sdb.add(rec)
            sdb.commit()
            sdb.refresh(rec)
            rec_id = rec.id
        yield _sse({"type": "done", "id": rec_id, "status": status, "metrics": metrics,
                    "elapsed_ms": round((time.perf_counter() - start) * 1000)})

    return StreamingResponse(event_gen(), media_type="text/event-stream")
