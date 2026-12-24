from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import require_roles
from app.database import get_db
from app.models import AgentExecutionLog, KnowledgeBaseVersion, SensitiveWordRule, User
from app.rag.vector_store import kb_instance

router = APIRouter(prefix="/api/admin", tags=["管理后台"])


class KBVersionReq(BaseModel):
    version_tag: str
    description: str = ""


class SensitiveWordReq(BaseModel):
    word: str
    category: str = "合规风控"
    action: str = "warn"


class InspectLogReq(BaseModel):
    inspection_status: str  # approved | flagged


@router.post("/kb/ingest")
def trigger_kb_ingest(
    req: KBVersionReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    stats = kb_instance.ingest_from_kb_dir()
    db.query(KnowledgeBaseVersion).update({"is_active": False})
    ver = KnowledgeBaseVersion(
        version_tag=req.version_tag,
        description=req.description,
        doc_count=stats["doc_files"],
        chunk_count=stats["chunks"],
        is_active=True,
        created_by=current_user.username,
    )
    db.add(ver)
    db.commit()
    return {"version": req.version_tag, **stats}


@router.get("/kb/versions")
def list_kb_versions(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return db.query(KnowledgeBaseVersion).order_by(KnowledgeBaseVersion.created_at.desc()).all()


@router.get("/monitor/logs")
def list_agent_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return db.query(AgentExecutionLog).order_by(AgentExecutionLog.created_at.desc()).limit(limit).all()


@router.post("/monitor/logs/{log_id}/inspect")
def inspect_agent_log(
    log_id: int,
    req: InspectLogReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    log = db.query(AgentExecutionLog).filter(AgentExecutionLog.id == log_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="日志不存在")
    log.inspection_status = req.inspection_status
    db.commit()
    return {"id": log.id, "inspection_status": log.inspection_status}


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    users = db.query(User).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "employee_id": u.employee_id,
            "role": u.role,
            "full_name": u.full_name,
            "is_active": u.is_active,
        }
        for u in users
    ]


@router.get("/security/words")
def list_sensitive_words(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return db.query(SensitiveWordRule).all()


@router.post("/security/words")
def add_sensitive_word(
    req: SensitiveWordReq,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    rule = SensitiveWordRule(word=req.word, category=req.category, action=req.action)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule
