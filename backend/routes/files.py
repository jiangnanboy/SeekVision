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

        # Read and check size
        content = await f.read()
        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(status_code=400, detail=f"File too large: {f.filename}")

        # Save with unique name
        unique_name = f"{uuid.uuid4().hex}_{f.filename}"
        filepath = os.path.join(project_dir, unique_name)
        with open(filepath, "wb") as out:
            out.write(content)

        file_type = "video" if ext in VIDEO_EXTENSIONS else "image"

        db_file = ProjectFile(
            project_id=project_id,
            filename=f.filename,
            filepath=filepath,
            file_type=file_type,
            file_size=len(content),
            indexed=0
        )
        db.add(db_file)
        db.commit()
        db.refresh(db_file)

        uploaded.append({
            "id": db_file.id,
            "filename": f.filename,
            "file_type": file_type,
            "file_size": len(content)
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
            "created_at": str(f.created_at)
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

    db.delete(f)
    db.commit()
    return {"status": "deleted"}
