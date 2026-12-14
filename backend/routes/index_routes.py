"""觅影 — 索引管理路由。

索引为 CPU 密集任务（逐文件检测 + 逐区域嵌入），因此与智能分析一样采用
异步 job 模型：提交后返回 job_id，前端轮询进度，避免请求超时。
"""

import os
import shutil
import time
import threading
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project, ProjectFile, SessionLocal
from auth import get_current_user
from config import INDEX_DIR, IMPORT_DIR, UPLOAD_DIR, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS

router = APIRouter(prefix="/api/projects/{project_id}/index", tags=["Index"])

# In-memory cache of VideoRAG instances
_rag_instances: dict = {}

# job_id -> job dict；线程安全由 _JOB_LOCK 保护
_INDEX_JOBS = {}
_JOB_LOCK = threading.Lock()

# 并发索引任务上限（CPU 密集，防止用户无限开线程）
_MAX_INDEX_JOBS = int(os.getenv("MAX_INDEX_JOBS", "2"))
_JOB_SEM = threading.BoundedSemaphore(_MAX_INDEX_JOBS)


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

    try:
        rag = VideoRAG(**kwargs)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"VideoRAG 引擎初始化失败：{e}")

    _rag_instances[project_id] = rag
    return rag


def _drop_rag(project_id: int):
    """删除项目或清空索引时清理内存中的 RAG 实例。"""
    _rag_instances.pop(project_id, None)


def _is_allowed_folder(project_id: int, folder_path: str) -> bool:
    """folder_path 必须位于受控导入目录 IMPORT_DIR 或项目上传目录 UPLOAD_DIR/{project_id} 内。

    防止登录用户通过 index_folder 索引服务器任意目录（任意文件读取）。
    """
    try:
        real = os.path.realpath(folder_path)
    except Exception:
        return False
    allowed_roots = [
        os.path.realpath(IMPORT_DIR),
        os.path.realpath(os.path.join(UPLOAD_DIR, str(project_id))),
    ]
    for root in allowed_roots:
        if real == root or real.startswith(root + os.sep):
            return True
    return False


# --------------------------------------------------------------------------- 异步任务
def _new_job(project_id: int, kind: str, folder_path: str = "") -> str:
    job_id = uuid.uuid4().hex[:12]
    with _JOB_LOCK:
        _INDEX_JOBS[job_id] = {
            "id": job_id,
            "project_id": int(project_id),
            "kind": kind,
            "folder_path": folder_path,
            "status": "running",
            "message": "准备索引…",
            "total": 0,
            "processed": 0,
            "indexed_count": 0,
            "skipped_missing": 0,
            "total_regions": 0,
            "errors": [],
            "error": None,
            "created_at": time.time(),
            "finished_at": None,
        }
    return job_id


def _update_job(job_id: str, **fields):
    with _JOB_LOCK:
        job = _INDEX_JOBS.get(job_id)
        if job:
            job.update(fields)


def _run_job_wrapped(fn, *args, **kwargs):
    """线程包装：任务结束后释放并发信号量。"""
    try:
        fn(*args, **kwargs)
    finally:
        _JOB_SEM.release()


def _finish_job(job_id: str, status: str, message: str, error: str = None, **fields):
    with _JOB_LOCK:
        job = _INDEX_JOBS.get(job_id)
        if job:
            job["status"] = status
            job["message"] = message
            job["error"] = error
            job["finished_at"] = time.time()
            job.update(fields)


def _get_job(job_id: str):
    with _JOB_LOCK:
        job = _INDEX_JOBS.get(job_id)
        return dict(job) if job else None


def _run_index_job(job_id: str, project_id: int):
    """线程体：逐个索引未处理文件，并更新进度。"""
    db = SessionLocal()
    try:
        files = db.query(ProjectFile).filter(
            ProjectFile.project_id == project_id,
            ProjectFile.indexed == 0
        ).all()
        total = len(files)
        _update_job(job_id, total=total, message=f"共 {total} 个文件待索引")

        if total == 0:
            _finish_job(job_id, "done", "没有待索引的新文件", indexed_count=0)
            return

        rag = _get_rag(project_id, db)

        indexed = 0
        skipped_missing = 0
        for i, f in enumerate(files, 1):
            _update_job(job_id, processed=i, message=f"正在索引：{f.filename}")
            try:
                if not os.path.exists(f.filepath):
                    skipped_missing += 1
                    _update_job(job_id, skipped_missing=skipped_missing)
                    continue
                rag.index(f.filepath)
                f.indexed = 1
                db.commit()
                indexed += 1
                _update_job(job_id, indexed_count=indexed, total_regions=rag.count())
            except Exception as e:  # noqa: BLE001
                print(f"[Index] Error indexing {f.filename}: {e}")
                errors = list(_get_job(job_id).get("errors") or [])
                errors.append({"file": f.filename, "error": str(e)[:200]})
                _update_job(job_id, errors=errors)

        _finish_job(
            job_id, "done",
            f"索引完成：成功 {indexed} 个文件，缺失 {skipped_missing} 个",
            indexed_count=indexed, total_regions=rag.count(),
        )
    except Exception as e:  # noqa: BLE001
        _finish_job(job_id, "error", "索引失败", error=str(e))
    finally:
        db.close()


def _run_folder_job(job_id: str, project_id: int, folder_path: str):
    """线程体：索引服务器指定目录。

    将受控目录内的图片/视频复制到项目上传目录并登记为 ProjectFile，
    使其在文件列表中可见、可单独删除，并复用增量索引逻辑。
    """
    db = SessionLocal()
    try:
        _update_job(job_id, message=f"正在扫描目录：{folder_path}")
        found = []
        for root, _dirs, names in os.walk(folder_path):
            for n in names:
                ext = os.path.splitext(n)[1].lower()
                if ext in IMAGE_EXTENSIONS or ext in VIDEO_EXTENSIONS:
                    found.append(os.path.join(root, n))
        if not found:
            _finish_job(job_id, "done", "目录中没有图片或视频文件", total_regions=0)
            return

        project_dir = os.path.join(UPLOAD_DIR, str(project_id))
        os.makedirs(project_dir, exist_ok=True)
        added = 0
        for src in found:
            base = os.path.basename(src)
            ext = os.path.splitext(base)[1].lower()
            dst = os.path.join(project_dir, f"{uuid.uuid4().hex}_{base}")
            try:
                shutil.copy2(src, dst)
                file_type = "video" if ext in VIDEO_EXTENSIONS else "image"
                db.add(ProjectFile(
                    project_id=project_id,
                    filename=base,
                    filepath=dst,
                    file_type=file_type,
                    file_size=os.path.getsize(dst),
                    indexed=0,
                ))
                db.commit()
                added += 1
            except Exception as e:  # noqa: BLE001
                print(f"[Index] 复制文件失败 {base}: {e}")
                errors = list(_get_job(job_id).get("errors") or [])
                errors.append({"file": base, "error": str(e)[:200]})
                _update_job(job_id, errors=errors)
        _update_job(job_id, message=f"已登记 {added} 个文件，开始索引…")
        # 复用增量索引逻辑（索引所有 indexed=0 的文件，含刚登记的文件）
        _run_index_job(job_id, project_id)
    except Exception as e:  # noqa: BLE001
        _finish_job(job_id, "error", "目录索引失败", error=str(e))
    finally:
        db.close()


# --------------------------------------------------------------------------- 端点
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

    files = db.query(ProjectFile).filter(
        ProjectFile.project_id == project_id,
        ProjectFile.indexed == 0
    ).all()
    if not files:
        return {"status": "success", "message": "No new files to index", "indexed_count": 0}

    if not _JOB_SEM.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="并发索引任务过多，请稍后再试")
    job_id = _new_job(project_id, "run")
    threading.Thread(target=_run_job_wrapped, args=(_run_index_job, job_id, project_id), daemon=True).start()
    return {"status": "started", "job_id": job_id}


@router.get("/jobs/{job_id}")
def index_job(
    project_id: int,
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    job = _get_job(job_id)
    if job is None or str(job.get("project_id")) != str(project_id):
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/jobs")
def list_index_jobs(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    with _JOB_LOCK:
        jobs = [dict(j) for j in _INDEX_JOBS.values() if j.get("project_id") == int(project_id)]
    return {"jobs": jobs}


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

    files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
    total_files = len(files)
    indexed_files = sum(1 for f in files if f.indexed)
    missing_files = sum(1 for f in files if not os.path.exists(f.filepath))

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
        "missing_files": missing_files,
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
        _drop_rag(project_id)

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
    """Index a specific folder path on the server (异步任务)。"""
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not req.folder_path or not os.path.isdir(req.folder_path):
        raise HTTPException(status_code=400, detail="Invalid folder path")
    if not _is_allowed_folder(project_id, req.folder_path):
        raise HTTPException(
            status_code=403,
            detail=f"仅允许索引受控目录：{IMPORT_DIR} 或项目上传目录下的路径",
        )

    if not _JOB_SEM.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="并发索引任务过多，请稍后再试")
    job_id = _new_job(project_id, "folder", req.folder_path)
    threading.Thread(target=_run_job_wrapped, args=(_run_folder_job, job_id, project_id, req.folder_path), daemon=True).start()
    return {"status": "started", "job_id": job_id}
