"""觅影 — 智能分析路由（交通计数 / 停车监控 / 安全区告警）。

分析任务为 CPU 密集的异步任务：提交后返回 job_id，前端轮询
GET /api/projects/{id}/analytics/jobs/{job_id} 获取结果与产物 URL。
"""

import os
import uuid
from typing import Optional, List, Dict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project, ProjectFile
from auth import get_current_user

router = APIRouter(prefix="/api/projects/{project_id}/analytics", tags=["Analytics"])


# --------------------------------------------------------------------------- 请求模型
class TrafficRequest(BaseModel):
    file_id: int
    lines: List[Dict]
    classes: List[str] = ["car", "truck", "bus", "motorcycle"]
    imgsz: int = 640
    conf: float = 0.3
    max_seconds: Optional[float] = None
    every: int = 1
    out_width: Optional[int] = None
    align: bool = False
    merge_riders: bool = False


class ParkingRequest(BaseModel):
    file_id: int
    areas: List[Dict]
    classes: List[str] = ["car", "truck", "bus"]
    imgsz: int = 960
    conf: float = 0.25
    max_seconds: Optional[float] = None
    every: int = 1
    out_width: Optional[int] = None
    align: bool = True
    park_speed: float = 0.025


class ZoneRequest(BaseModel):
    file_id: int
    zones: List[Dict] = []
    bubble: Optional[Dict] = None
    imgsz: int = 640
    conf: float = 0.35
    max_seconds: Optional[float] = None
    every: int = 1
    out_width: Optional[int] = None
    dwell_s: float = 0.5


class LanesRequest(BaseModel):
    file_id: int
    zones: List[Dict]
    classes: List[str] = ["car", "truck", "bus", "motorcycle"]
    imgsz: int = 640
    conf: float = 0.3
    max_seconds: Optional[float] = None
    every: int = 1
    out_width: Optional[int] = None


class ImageCountRequest(BaseModel):
    file_id: int
    areas: List[Dict]
    classes: List[str] = ["car", "truck", "bus", "motorcycle"]
    imgsz: int = 960
    conf: float = 0.3
    tiles: Optional[str] = None  # 例如 "2x3"，空为单次推理
    merge_riders: bool = False
    anchor: str = "footprint"


class ImageParkingRequest(BaseModel):
    file_id: int
    areas: List[Dict]
    classes: List[str] = ["car", "truck", "bus"]
    imgsz: int = 960
    conf: float = 0.25
    tiles: Optional[str] = None


class ImageZoneRequest(BaseModel):
    file_id: int
    zones: List[Dict]
    imgsz: int = 960
    conf: float = 0.3
    tiles: Optional[str] = None


# --------------------------------------------------------------------------- 公共
def _get_video_file(project_id: int, file_id: int, user: User, db: Session) -> ProjectFile:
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
    if f.file_type != "video":
        raise HTTPException(status_code=400, detail="分析功能当前仅支持视频文件")
    if not f.filepath or not os.path.exists(f.filepath):
        raise HTTPException(status_code=404, detail="视频文件在磁盘上不存在")
    return f


def _get_image_file(project_id: int, file_id: int, user: User, db: Session) -> ProjectFile:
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
    if f.file_type != "image":
        raise HTTPException(status_code=400, detail="图片分析需要选择图片文件")
    if not f.filepath or not os.path.exists(f.filepath):
        raise HTTPException(status_code=404, detail="图片文件在磁盘上不存在")
    return f


def _ensure_engine_ready():
    try:
        from analytics import service
        return service.check_ready()
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"分析引擎不可用：{e}")


def _clean_optional(d: dict):
    """去掉值为 None 的字段，避免覆盖 usecase 内部默认值。"""
    return {k: v for k, v in d.items() if v is not None}


def _parse_tiles(s: Optional[str]):
    """把 "2x3" 解析为 (2, 3)；空/非法返回 None。"""
    if not s:
        return None
    try:
        h, w = s.lower().split("x")
        return (int(h), int(w))
    except Exception:
        return None


def _new_image_output(project_id: int) -> tuple:
    """为单图分析创建输出目录，返回 (out_path, url)。"""
    from config import ANALYTICS_DIR
    from analytics import service
    job_id = uuid.uuid4().hex[:12]
    out_dir = os.path.join(ANALYTICS_DIR, str(project_id), "images", job_id)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "result.jpg")
    return out_path, service.output_url(out_path)


# --------------------------------------------------------------------------- 端点
@router.get("/models")
def list_models(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    from analytics import service
    return {"models": [{"imgsz": s, "path": p} for s, p in service.list_models()]}


@router.post("/traffic")
def run_traffic(
    project_id: int,
    req: TrafficRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    f = _get_video_file(project_id, req.file_id, user, db)

    from analytics import service
    cfg = _clean_optional({
        "video": f.filepath,
        "classes": req.classes,
        "lines": req.lines,
        "imgsz": req.imgsz,
        "conf": req.conf,
        "max_seconds": req.max_seconds,
        "every": req.every,
        "out_width": req.out_width,
        "align": req.align,
        "merge_riders": req.merge_riders,
    })
    try:
        job_id = service.start_job(project_id, "traffic", cfg)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "started", "job_id": job_id}


@router.post("/parking")
def run_parking(
    project_id: int,
    req: ParkingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    f = _get_video_file(project_id, req.file_id, user, db)

    from analytics import service
    cfg = _clean_optional({
        "video": f.filepath,
        "areas": req.areas,
        "classes": req.classes,
        "imgsz": req.imgsz,
        "conf": req.conf,
        "max_seconds": req.max_seconds,
        "every": req.every,
        "out_width": req.out_width,
        "align": req.align,
        "park_speed": req.park_speed,
    })
    try:
        job_id = service.start_job(project_id, "parking", cfg)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "started", "job_id": job_id}


@router.post("/zones")
def run_zones(
    project_id: int,
    req: ZoneRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    f = _get_video_file(project_id, req.file_id, user, db)

    from analytics import service
    cfg = _clean_optional({
        "video": f.filepath,
        "zones": req.zones,
        "bubble": req.bubble,
        "imgsz": req.imgsz,
        "conf": req.conf,
        "max_seconds": req.max_seconds,
        "every": req.every,
        "out_width": req.out_width,
        "dwell_s": req.dwell_s,
    })
    try:
        job_id = service.start_job(project_id, "zone", cfg)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "started", "job_id": job_id}


@router.post("/lanes")
def run_lanes(
    project_id: int,
    req: LanesRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    f = _get_video_file(project_id, req.file_id, user, db)

    from analytics import service
    cfg = _clean_optional({
        "video": f.filepath,
        "zones": req.zones,
        "classes": req.classes,
        "imgsz": req.imgsz,
        "conf": req.conf,
        "max_seconds": req.max_seconds,
        "every": req.every,
        "out_width": req.out_width,
    })
    try:
        job_id = service.start_job(project_id, "lanes", cfg)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "started", "job_id": job_id}


@router.get("/jobs/{job_id}")
def job_status(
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

    from analytics import service
    job = service.get_job(job_id)
    if job is None or str(job.get("project_id")) != str(project_id):
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/jobs/{job_id}/cancel")
def job_cancel(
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

    from analytics import service
    job = service.get_job(job_id)
    if job is None or str(job.get("project_id")) != str(project_id):
        raise HTTPException(status_code=404, detail="Job not found")
    if not service.cancel_job(job_id):
        raise HTTPException(status_code=400, detail="任务不在运行中，无法取消")
    return {"status": "cancelling"}


@router.get("/jobs")
def list_jobs(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    from analytics import service
    return {"jobs": service.list_jobs(project_id)}


# --------------------------------------------------------------------------- 单图分析
@router.post("/image/count")
def image_count(
    project_id: int,
    req: ImageCountRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    f = _get_image_file(project_id, req.file_id, user, db)
    out_path, url = _new_image_output(project_id)

    from analytics import service
    try:
        result = service.run_image_analysis(
            "count", f.filepath, out_path, req.areas,
            imgsz=req.imgsz, conf=req.conf, classes=req.classes,
            tiles=_parse_tiles(req.tiles), merge=req.merge_riders, anchor=req.anchor)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "done", "image_url": url, "result": result}


@router.post("/image/parking")
def image_parking(
    project_id: int,
    req: ImageParkingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    f = _get_image_file(project_id, req.file_id, user, db)
    out_path, url = _new_image_output(project_id)

    from analytics import service
    try:
        result = service.run_image_analysis(
            "parking", f.filepath, out_path, req.areas,
            imgsz=req.imgsz, conf=req.conf, classes=req.classes,
            tiles=_parse_tiles(req.tiles))
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "done", "image_url": url, "result": result}


@router.post("/image/zones")
def image_zones(
    project_id: int,
    req: ImageZoneRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    _ensure_engine_ready()
    f = _get_image_file(project_id, req.file_id, user, db)
    out_path, url = _new_image_output(project_id)

    from analytics import service
    try:
        result = service.run_image_analysis(
            "zone", f.filepath, out_path, req.zones,
            imgsz=req.imgsz, conf=req.conf, classes=["person"],
            tiles=_parse_tiles(req.tiles))
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "done", "image_url": url, "result": result}
