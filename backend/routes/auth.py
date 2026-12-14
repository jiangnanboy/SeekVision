"""觅影 — 认证路由"""
import time
import threading
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project
from auth import hash_password, verify_password, create_access_token, get_current_user

router = APIRouter(prefix="/api/auth", tags=["Auth"])

# 简单内存限流：防止暴力破解登录 / 批量注册。按客户端 IP 统计，进程重启后清零。
_RATE_LIMIT_LOCK = threading.Lock()
_LOGIN_ATTEMPTS = defaultdict(deque)
_REGISTER_ATTEMPTS = defaultdict(deque)


def _enforce_rate_limit(request: Request, bucket: dict, limit: int, window_s: int = 60):
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    with _RATE_LIMIT_LOCK:
        dq = bucket[ip]
        while dq and now - dq[0] > window_s:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
        dq.append(now)


class RegisterRequest(BaseModel):
    username: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    must_change_password: bool = False


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


@router.post("/register", response_model=TokenResponse)
def register(request: Request, req: RegisterRequest, db: Session = Depends(get_db)):
    _enforce_rate_limit(request, _REGISTER_ATTEMPTS, limit=5, window_s=60)
    if len(req.username) < 3:
        raise HTTPException(status_code=400, detail="Username too short (min 3)")
    if len(req.password) < 4:
        raise HTTPException(status_code=400, detail="Password too short (min 4)")

    existing = db.query(User).filter(User.username == req.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username already taken")

    user = User(
        username=req.username,
        password_hash=hash_password(req.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # 自动创建默认项目，新用户登录即可进入功能页
    db.add(Project(
        name="默认项目",
        description="自动创建的项目，可在此上传图片/视频进行检索与分析",
        owner_id=user.id,
        store_type="sqlite",
        ocr_enabled=0,
        multimodal_model="",
    ))
    db.commit()

    token = create_access_token(user.id)
    return TokenResponse(
        access_token=token, username=user.username,
        must_change_password=bool(user.must_change_password),
    )


@router.post("/login", response_model=TokenResponse)
def login(request: Request, req: LoginRequest, db: Session = Depends(get_db)):
    _enforce_rate_limit(request, _LOGIN_ATTEMPTS, limit=10, window_s=60)
    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    token = create_access_token(user.id)
    return TokenResponse(
        access_token=token, username=user.username,
        must_change_password=bool(user.must_change_password),
    )


@router.post("/change-password")
def change_password(
    req: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(req.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="原密码错误")
    if len(req.new_password) < 4:
        raise HTTPException(status_code=400, detail="新密码太短（至少 4 位）")
    user.password_hash = hash_password(req.new_password)
    user.must_change_password = 0
    db.commit()
    return {"status": "changed"}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "username": user.username,
        "must_change_password": bool(user.must_change_password),
        "created_at": str(user.created_at),
    }
