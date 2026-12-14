"""觅影 — 项目路由"""
import os
import shutil
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project, SearchHistory
from auth import get_current_user
from config import UPLOAD_DIR, INDEX_DIR, ANALYTICS_DIR
from routes.index_routes import _drop_rag

router = APIRouter(prefix="/api/projects", tags=["Projects"])


class CreateProjectRequest(BaseModel):
    name: str
    description: str = ""
    store_type: str = "sqlite"
    ocr_enabled: bool = False
    multimodal_model: str = ""


class ProjectResponse(BaseModel):
    id: int
    name: str
    description: str
    store_type: str
    ocr_enabled: bool
    multimodal_model: str
    file_count: int
    indexed_count: int
    created_at: str

    class Config:
        from_attributes = True


@router.get("/", response_model=list[ProjectResponse])
def list_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    projects = db.query(Project).filter(Project.owner_id == user.id).all()
    result = []
    for p in projects:
        files = [f for f in p.files]
        result.append(ProjectResponse(
            id=p.id,
            name=p.name,
            description=p.description,
            store_type=p.store_type,
            ocr_enabled=bool(p.ocr_enabled),
            multimodal_model=p.multimodal_model,
            file_count=len(files),
            indexed_count=sum(1 for f in files if f.indexed),
            created_at=str(p.created_at)
        ))
    return result


@router.post("/", response_model=ProjectResponse)
def create_project(
    req: CreateProjectRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = Project(
        name=req.name,
        description=req.description,
        owner_id=user.id,
        store_type=req.store_type,
        ocr_enabled=1 if req.ocr_enabled else 0,
        multimodal_model=req.multimodal_model
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return ProjectResponse(
        id=project.id, name=project.name, description=project.description,
        store_type=project.store_type, ocr_enabled=bool(project.ocr_enabled),
        multimodal_model=project.multimodal_model,
        file_count=0, indexed_count=0, created_at=str(project.created_at)
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    files = [f for f in project.files]
    return ProjectResponse(
        id=project.id, name=project.name, description=project.description,
        store_type=project.store_type, ocr_enabled=bool(project.ocr_enabled),
        multimodal_model=project.multimodal_model,
        file_count=len(files), indexed_count=sum(1 for f in files if f.indexed),
        created_at=str(project.created_at)
    )


@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Delete uploaded files
    project_dir = os.path.join(UPLOAD_DIR, str(project_id))
    if os.path.exists(project_dir):
        shutil.rmtree(project_dir, ignore_errors=True)

    # Delete index
    index_dir = os.path.join(INDEX_DIR, str(project_id))
    if os.path.exists(index_dir):
        shutil.rmtree(index_dir, ignore_errors=True)

    # Delete analytics outputs
    analytics_dir = os.path.join(ANALYTICS_DIR, str(project_id))
    if os.path.exists(analytics_dir):
        shutil.rmtree(analytics_dir, ignore_errors=True)

    # Drop in-memory RAG instance
    _drop_rag(project_id)

    # 停止该项目的实时监控会话（后台线程持续占摄像头/CPU，必须主动停）
    try:
        from analytics import live
        for s in live.list_sessions(project_id):
            live.stop_session(s.get("session_id"), project_id)
    except Exception as e:  # noqa: BLE001
        print(f"[Projects] 停止监控会话失败：{e}")

    db.delete(project)
    db.commit()
    return {"status": "deleted"}
