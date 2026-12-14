"""觅影 — 受保护的媒体文件服务。

替代 main.py 中无鉴权的 StaticFiles mount，为 /uploads 与 /analytics 提供鉴权：

    * 支持 Authorization: Bearer <token> 头，或 ?token=<token> 查询参数
      （前端 <img>/<video> 标签无法携带请求头，因此需要查询参数兜底）。
    * 校验路径首段 project_id 是否属于当前用户。
    * realpath 前缀校验，防止目录穿越。

注意：把 token 放在 URL 查询参数中会进入浏览器历史/日志，仅作为媒体标签
无法自定义请求头时的兜底；对敏感环境建议改用 Cookie 或前端 blob 化获取。
"""

import os

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from models import get_db, User, Project
from config import UPLOAD_DIR, ANALYTICS_DIR, SECRET_KEY, ALGORITHM

router = APIRouter(tags=["Media"])

# auto_error=False：允许请求不带 header（此时尝试从 ?token= 查询参数读取）
_oauth2_optional = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def _decode_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("user_id")
    except JWTError:
        return None


def get_media_user(
    token: str = Depends(_oauth2_optional),
    query_token: str = Query(None, alias="token"),
    db: Session = Depends(get_db),
) -> User:
    t = token or query_token
    if not t:
        raise HTTPException(status_code=401, detail="Not authenticated")
    user_id = _decode_token(t)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    return user


def _assert_project_owner(project_id: int, user: User, db: Session):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")


def _safe_join(root: str, project_id: int, rel_path: str) -> str:
    """在 root/{project_id} 内安全解析 rel_path，越界抛 403。"""
    base = os.path.realpath(os.path.join(root, str(project_id)))
    full = os.path.realpath(os.path.join(base, rel_path))
    if full != base and not full.startswith(base + os.sep):
        raise HTTPException(status_code=403, detail="Forbidden")
    return full


def _serve_file(full: str):
    if not os.path.isfile(full):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(full, content_disposition_type="inline")


@router.get("/uploads/{project_id}/{file_path:path}")
def serve_upload(
    project_id: int,
    file_path: str,
    user: User = Depends(get_media_user),
    db: Session = Depends(get_db),
):
    _assert_project_owner(project_id, user, db)
    full = _safe_join(UPLOAD_DIR, project_id, file_path)
    return _serve_file(full)


@router.get("/analytics/{project_id}/{file_path:path}")
def serve_analytics(
    project_id: int,
    file_path: str,
    user: User = Depends(get_media_user),
    db: Session = Depends(get_db),
):
    _assert_project_owner(project_id, user, db)
    full = _safe_join(ANALYTICS_DIR, project_id, file_path)
    return _serve_file(full)
