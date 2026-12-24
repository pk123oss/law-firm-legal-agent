from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["认证与账号"])


class RegisterReq(BaseModel):
    username: str
    password: str
    full_name: Optional[str] = None
    phone: Optional[str] = None


class LoginReq(BaseModel):
    account: str  # 用户名或律师工号
    password: str


@router.post("/register")
def register(req: RegisterReq, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == req.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(
        username=req.username,
        password_hash=hash_password(req.password),
        role="client",
        full_name=req.full_name or req.username,
        phone=req.phone,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"id": user.id, "username": user.username, "role": user.role}


@router.post("/login")
def login(req: LoginReq, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter((User.username == req.account) | (User.employee_id == req.account))
        .first()
    )
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被禁用")
    token = create_access_token({"sub": user.username, "role": user.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "employee_id": user.employee_id,
            "role": user.role,
            "full_name": user.full_name,
        },
    }


@router.get("/me")
def me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "employee_id": current_user.employee_id,
        "role": current_user.role,
        "full_name": current_user.full_name,
        "phone": current_user.phone,
    }
