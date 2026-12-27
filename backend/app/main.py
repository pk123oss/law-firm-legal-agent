from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import hash_password
from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import KnowledgeBaseVersion, SensitiveWordRule, User
from app.rag.vector_store import kb_instance
from app.routers import admin, auth, client, lawyer, model


def _seed_initial_data():
    db = SessionLocal()
    try:
        seeds = [
            ("client_demo", None, "client123", "client", "张先生（客户）"),
            ("lawyer_demo", "L001", "lawyer123", "lawyer", "李律师（执业律师）"),
            ("admin", "A001", "admin123", "admin", "系统管理员"),
        ]
        for uname, eid, pwd, role, fname in seeds:
            if not db.query(User).filter(User.username == uname).first():
                db.add(
                    User(
                        username=uname,
                        employee_id=eid,
                        password_hash=hash_password(pwd),
                        role=role,
                        full_name=fname,
                    )
                )
        if not db.query(SensitiveWordRule).first():
            db.add(SensitiveWordRule(word="伪造证据", category="执业合规", action="block"))
        if not db.query(KnowledgeBaseVersion).first():
            stats = kb_instance.ingest_from_kb_dir()
            db.add(
                KnowledgeBaseVersion(
                    version_tag="v1.0.0",
                    description="初始本地法律知识库（法条+合同风险规则+12类文书模板+典型案例）",
                    doc_count=stats["doc_files"],
                    chunk_count=stats["chunks"],
                    is_active=True,
                )
            )
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _seed_initial_data()
    yield


app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(client.router)
app.include_router(lawyer.router)
app.include_router(admin.router)
app.include_router(model.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "ollama_model": settings.OLLAMA_MODEL,
        "kb_chunks": kb_instance.collection.count(),
    }
