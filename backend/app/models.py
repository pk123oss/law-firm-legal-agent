from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    employee_id = Column(String(32), unique=True, index=True, nullable=True)  # 律师工号
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="client", nullable=False)  # client | lawyer | admin
    full_name = Column(String(64), nullable=True)
    phone = Column(String(32), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class ConsultationSession(Base):
    __tablename__ = "consultation_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(128), default="法律咨询会话")
    domain = Column(String(64), default="综合")
    created_at = Column(DateTime, default=datetime.utcnow)
    messages = relationship("ConsultationMessage", back_populates="session", cascade="all, delete-orphan")


class ConsultationMessage(Base):
    __tablename__ = "consultation_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("consultation_sessions.id"), nullable=False)
    role = Column(String(16), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    cited_articles_json = Column(Text, default="[]")
    similar_cases_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=datetime.utcnow)
    session = relationship("ConsultationSession", back_populates="messages")


class ContractReviewTask(Base):
    __tablename__ = "contract_review_tasks"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    lawyer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    title = Column(String(128), nullable=False)
    contract_type = Column(String(64), default="通用合同")
    original_text = Column(Text, nullable=False)
    ai_report_json = Column(Text, default="{}")
    ai_draft_text = Column(Text, default="")
    lawyer_final_text = Column(Text, default="")
    lawyer_comment = Column(Text, default="")
    status = Column(String(32), default="ai_reviewed")  # pending_ai | ai_reviewed | lawyer_reviewing | finalized
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ContractVersionLog(Base):
    __tablename__ = "contract_version_logs"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("contract_review_tasks.id"), nullable=False)
    editor_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    editor_role = Column(String(20), nullable=False)
    version_label = Column(String(64), nullable=False)  # AI初审稿 | 律师复核修改 | 律师终稿
    content_snapshot = Column(Text, nullable=False)
    change_note = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class AgentExecutionLog(Base):
    __tablename__ = "agent_execution_logs"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, nullable=True)
    session_id = Column(Integer, nullable=True)
    workflow_name = Column(String(64), nullable=False)  # contract_review | rag_qa | doc_gen
    node_name = Column(String(64), nullable=False)
    input_summary = Column(Text, default="")
    output_summary = Column(Text, default="")
    duration_ms = Column(Integer, default=0)
    status = Column(String(20), default="success")
    inspection_status = Column(String(20), default="pending")  # pending | approved | flagged
    created_at = Column(DateTime, default=datetime.utcnow)


class LegalDocumentRecord(Base):
    __tablename__ = "legal_document_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    doc_type = Column(String(64), nullable=False)
    form_data_json = Column(Text, default="{}")
    generated_content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class KnowledgeBaseVersion(Base):
    __tablename__ = "kb_versions"

    id = Column(Integer, primary_key=True, index=True)
    version_tag = Column(String(32), unique=True, nullable=False)
    description = Column(String(255), default="")
    doc_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_by = Column(String(64), default="admin")
    created_at = Column(DateTime, default=datetime.utcnow)


class SensitiveWordRule(Base):
    __tablename__ = "sensitive_word_rules"

    id = Column(Integer, primary_key=True, index=True)
    word = Column(String(64), unique=True, nullable=False)
    category = Column(String(32), default="合规风控")
    action = Column(String(16), default="warn")  # block | warn
    is_active = Column(Boolean, default=True)
