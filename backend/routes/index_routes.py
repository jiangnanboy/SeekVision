"""觅影 — 索引管理路由"""
import os
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project, ProjectFile
from auth import get_current_user
from config import INDEX_DIR

router = APIRouter(prefix="/api/projects/{project_id}/index", tags=["Index"])

# In-memory cache of VideoRAG instances
_rag_instances: dict = {}


def _get_rag(project_id: int, db: Session):
    """Get or create VideoRAG instance for a project."""
    if project_id in _rag_instances:
        return _rag_instances[project_id]

    try:
        from videorag import VideoRAG
    except ImportError:
        raise HTTPException(status_code=500, detail="VideoRAG engine not available")

    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    index_path = os.path.join(INDEX_DIR, str(project_id))
    os.makedirs(index_path, exist_ok=True)

    # Build kwargs
    kwargs = {
        "store": project.store_type,
        "index_path": index_path,
    }
    if project.ocr_enabled:
        kwargs["ocr"] = True
    if project.multimodal_model:
        kwargs["multimodal"] = project.multimodal_model

    rag = VideoRAG(**kwargs)
    _rag_instances[project_id] = rag
    return rag


@router.post("/run")
def run_index(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Get all unindexed files
    files = db.query(ProjectFile).filter(
        ProjectFile.project_id == project_id,
        ProjectFile.indexed == 0
    ).all()

    if not files:
        return {"status": "success", "message": "No new files to index", "indexed_count": 0}

    rag = _get_rag(project_id, db)

    indexed_count = 0
    for f in files:
        try:
            if not os.path.exists(f.filepath):
                continue
            rag.index(f.filepath)
            f.indexed = 1
            db.commit()
            indexed_count += 1
        except Exception as e:
            print(f"[Index] Error indexing {f.filename}: {e}")

    return {
        "status": "success",
        "indexed_count": indexed_count,
        "total_indexed_regions": rag.count()
    }


@router.get("/status")
def index_status(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    total_files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).count()
    indexed_files = db.query(ProjectFile).filter(
        ProjectFile.project_id == project_id, ProjectFile.indexed == 1
    ).count()

    raginfo = {"regions": 0, "backend": "", "ocr": False, "multimodal": ""}
    if project_id in _rag_instances:
        rag = _rag_instances[project_id]
        raginfo = {
            "regions": rag.count(),
            "backend": rag._backend.name,
            "ocr": bool(rag._ocr is not None),
            "multimodal": rag._multimodal.model_name if rag._multimodal else ""
        }

    return {
        "total_files": total_files,
        "indexed_files": indexed_files,
        "unindexed_files": total_files - indexed_files,
        "rag": raginfo
    }


@router.delete("/clear")
def clear_index(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    # Clear RAG
    if project_id in _rag_instances:
        _rag_instances[project_id].clear()
        del _rag_instances[project_id]

    # Mark all files as unindexed
    db.query(ProjectFile).filter(ProjectFile.project_id == project_id).update({"indexed": 0})
    db.commit()

    return {"status": "cleared"}


class IndexFolderRequest(BaseModel):
    folder_path: str = ""


@router.post("/folder")
def index_folder(
    project_id: int,
    req: IndexFolderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Index a specific folder path on the server."""
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not req.folder_path or not os.path.isdir(req.folder_path):
        raise HTTPException(status_code=400, detail="Invalid folder path")

    rag = _get_rag(project_id, db)
    try:
        rag.index(req.folder_path)
        return {"status": "success", "total_indexed_regions": rag.count()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
