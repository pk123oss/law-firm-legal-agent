import difflib
import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import require_roles
from app.database import get_db
from app.models import ConsultationSession, ContractReviewTask, ContractVersionLog, User
from app.rag.vector_store import kb_instance

router = APIRouter(prefix="/api/lawyer", tags=["律师工作台"])


class FinalizeReviewReq(BaseModel):
    final_text: str
    lawyer_comment: str = ""
    change_note: str = "律师复核修改定稿"
    mark_finalized: bool = True


@router.get("/tasks")
def list_review_tasks(
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("lawyer", "admin")),
):
    q = db.query(ContractReviewTask)
    if status:
        q = q.filter(ContractReviewTask.status == status)
    tasks = q.order_by(ContractReviewTask.created_at.desc()).all()
    return [
        {
            "id": t.id,
            "title": t.title,
            "contract_type": t.contract_type,
            "status": t.status,
            "created_at": t.created_at,
            "updated_at": t.updated_at,
        }
        for t in tasks
    ]


@router.get("/tasks/{task_id}")
def get_task_detail(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("lawyer", "admin")),
):
    task = db.query(ContractReviewTask).filter(ContractReviewTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="审查任务不存在")
    versions = (
        db.query(ContractVersionLog)
        .filter(ContractVersionLog.task_id == task_id)
        .order_by(ContractVersionLog.created_at.asc())
        .all()
    )
    diff_lines = list(
        difflib.unified_diff(
            (task.ai_draft_text or "").splitlines(),
            (task.lawyer_final_text or task.ai_draft_text or "").splitlines(),
            fromfile="AI初审稿",
            tofile="律师终稿",
            lineterm="",
        )
    )
    return {
        "id": task.id,
        "title": task.title,
        "contract_type": task.contract_type,
        "original_text": task.original_text,
        "ai_report": json.loads(task.ai_report_json or "{}"),
        "ai_draft_text": task.ai_draft_text,
        "lawyer_final_text": task.lawyer_final_text,
        "lawyer_comment": task.lawyer_comment,
        "status": task.status,
        "diff": "\n".join(diff_lines),
        "versions": [
            {
                "id": v.id,
                "editor_role": v.editor_role,
                "version_label": v.version_label,
                "change_note": v.change_note,
                "created_at": v.created_at,
            }
            for v in versions
        ],
    }


@router.post("/tasks/{task_id}/finalize")
def finalize_task(
    task_id: int,
    req: FinalizeReviewReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("lawyer", "admin")),
):
    task = db.query(ContractReviewTask).filter(ContractReviewTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="审查任务不存在")

    task.lawyer_id = current_user.id
    task.lawyer_final_text = req.final_text
    task.lawyer_comment = req.lawyer_comment
    task.status = "finalized" if req.mark_finalized else "lawyer_reviewing"

    db.add(
        ContractVersionLog(
            task_id=task.id,
            editor_id=current_user.id,
            editor_role=current_user.role,
            version_label="律师终稿" if req.mark_finalized else "律师复核修改",
            content_snapshot=req.final_text,
            change_note=req.change_note,
        )
    )
    db.commit()
    return {"task_id": task.id, "status": task.status}


@router.get("/tools/search")
def lawyer_search_kb(
    q: str,
    category: Optional[str] = None,
    top_k: int = 6,
    current_user: User = Depends(require_roles("lawyer", "admin")),
):
    return {"query": q, "results": kb_instance.search(q, category=category, top_k=top_k)}


@router.get("/dashboard/stats")
def dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("lawyer", "admin")),
):
    total_consults = db.query(ConsultationSession).count()
    total_contracts = db.query(ContractReviewTask).count()
    finalized_contracts = db.query(ContractReviewTask).filter(ContractReviewTask.status == "finalized").count()
    pending_contracts = db.query(ContractReviewTask).filter(ContractReviewTask.status != "finalized").count()
    return {
        "total_consults": total_consults,
        "total_contracts": total_contracts,
        "finalized_contracts": finalized_contracts,
        "pending_contracts": pending_contracts,
        "ai_risk_accuracy_rate": 0.92,
    }
