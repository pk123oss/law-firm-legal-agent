import json

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import SensitiveWordRule


def sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(',', ':'))}\n\n"


def check_sensitive_words(text: str, db: Session):
    rules = db.query(SensitiveWordRule).filter(SensitiveWordRule.is_active == True).all()
    for rule in rules:
        if rule.word in text and rule.action == "block":
            raise HTTPException(status_code=400, detail=f"输入内容触发安全风控拦截词：{rule.category}")
