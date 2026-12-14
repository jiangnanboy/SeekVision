"""觅影 — 文件路由"""
import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session

from models import get_db, User, Project, ProjectFile
from auth import get_current_user
from config import UPLOAD_DIR, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS, MAX_UPLOAD_SIZE

router = APIRouter(prefix="/api/projects/{project_id}/files", tags=["Files"])


def get_project_dir(project_id: int) -> str:
    d = os.path.join(UPLOAD_DIR, str(project_id))
    os.makedirs(d, exist_ok=True)
    return d


def _file_url(filepath: str) -> str:
    """把本地文件路径转成 /uploads/... Web URL。"""
    try:
        rel = os.path.relpath(filepath, UPLOAD_DIR)
        return "/uploads/" + rel.replace(os.sep, "/")
    except Exception:
        return ""


@router.post("/upload")
async def upload_files(
    project_id: int,
    files: list[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    uploaded = []
    project_dir = get_project_dir(project_id)

    for f in files:
        # Check extension
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in IMAGE_EXTENSIONS and ext not in VIDEO_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {ext}. Allowed: images ({', '.join(IMAGE_EXTENSIONS)}), videos ({', '.join(VIDEO_EXTENSIONS)})"
            )

        # 流式保存（分块写入，避免整文件读入内存）
        safe_name = os.path.basename(f.filename or "file")
        unique_name = f"{uuid.uuid4().hex}_{safe_name}"
        filepath = os.path.join(project_dir, unique_name)
        file_size = 0
        try:
            with open(filepath, "wb") as out:
                while True:
                    chunk = await f.read(1024 * 1024)  # 1MB 分块
                    if not chunk:
                        break
                    file_size += len(chunk)
                    if file_size > MAX_UPLOAD_SIZE:
                        raise HTTPException(
                            status_code=400,
                            detail=f"File too large: {f.filename}"
                        )
                    out.write(chunk)
        except HTTPException:
            if os.path.exists(filepath):
                os.remove(filepath)
            raise
        except Exception:
            if os.path.exists(filepath):
                os.remove(filepath)
            raise

        file_type = "video" if ext in VIDEO_EXTENSIONS else "image"

        db_file = ProjectFile(
            project_id=project_id,
            filename=safe_name,
            filepath=filepath,
            file_type=file_type,
            file_size=file_size,
            indexed=0
        )
        db.add(db_file)
        db.commit()
        db.refresh(db_file)

        uploaded.append({
            "id": db_file.id,
            "filename": f.filename,
            "file_type": file_type,
            "file_size": file_size
        })

    return {"status": "success", "uploaded": uploaded, "count": len(uploaded)}


@router.get("/")
def list_files(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
    return [
        {
            "id": f.id, "filename": f.filename, "file_type": f.file_type,
            "file_size": f.file_size, "indexed": bool(f.indexed),
            "missing": not os.path.exists(f.filepath),
            "created_at": str(f.created_at),
            "url": _file_url(f.filepath),
        }
        for f in files
    ]


@router.delete("/{file_id}")
def delete_file(
    project_id: int,
    file_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    f = db.query(ProjectFile).filter(
        ProjectFile.id == file_id, ProjectFile.project_id == project_id
    ).first()
    if not f:
        raise HTTPException(status_code=404, detail="File not found")

    # Delete physical file
    if os.path.exists(f.filepath):
        os.remove(f.filepath)

    # 清理索引中的向量（仅当文件已索引过）
    if f.indexed:
        from routes.index_routes import _rag_instances, _get_rag
        rag = _rag_instances.get(project_id)
        if rag is None:
            try:
                rag = _get_rag(project_id, db)  # 懒加载，确保索引被清理
            except Exception as e:  # noqa: BLE001
                print(f"[Files] 加载索引引擎失败，跳过清理 {f.filename}: {e}")
                rag = None
        if rag is not None:
            try:
                rag.remove_file(f.filepath)
            except Exception as e:  # noqa: BLE001
                print(f"[Files] 清理索引失败 {f.filename}: {e}")

    db.delete(f)
    db.commit()
    return {"status": "deleted"}
