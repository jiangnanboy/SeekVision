"""觅影 — 实时监控路由。

启动/停止监控会话，前端轮询最新标注帧与统计。
视频源可为：摄像头序号("0")、RTSP/HTTP 地址，或项目内已上传的视频文件(file_id)。
"""

import os
import time
import asyncio
from typing import Optional, List, Dict

from fastapi import APIRouter, Depends, HTTPException, Response, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project, ProjectFile
from auth import get_current_user

router = APIRouter(prefix="/api/projects/{project_id}/monitor", tags=["Monitor"])


class StartMonitorRequest(BaseModel):
    kind: str  # traffic / parking / zone
    source: str = ""            # "0" / rtsp://... / http(s)://...
    file_id: Optional[int] = None  # 或使用项目内已上传视频
    camera: bool = False        # True=浏览器本机摄像头（推流模式，无需 source）
    # 检测参数
    imgsz: int = 640
    conf: float = 0.3
    every: int = 1
    classes: Optional[List[str]] = None
    iou: float = 0.25
    max_missed: int = 12
    # traffic
    lines: List[Dict] = []
    align: bool = False
    merge_riders: bool = False
    # parking
    areas: List[Dict] = []
    park_speed: float = 0.012
    # zone
    zones: List[Dict] = []
    bubble: Optional[Dict] = None
    dwell_s: float = 0.5


def _check_engine():
    try:
        from analytics import service
        service.check_ready()
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"分析引擎不可用：{e}")


def _probe_source(source: str) -> bool:
    """快速校验视频源（摄像头/RTSP/HTTP）是否可打开。探测失败不阻断，交给后台线程。"""
    try:
        import cv2
        cap = cv2.VideoCapture(source)
        # 限制打开超时，避免不可达的 RTSP/HTTP 阻塞请求过久
        if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
            cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 4000)
        ok = cap.isOpened()
        cap.release()
        return ok
    except Exception:
        return True


def _resolve_source(project_id: int, req: StartMonitorRequest, user: User, db: Session) -> str:
    if req.file_id is not None:
        project = db.query(Project).filter(Project.id == project_id, Project.owner_id == user.id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        f = db.query(ProjectFile).filter(ProjectFile.id == req.file_id, ProjectFile.project_id == project_id).first()
        if not f:
            raise HTTPException(status_code=404, detail="File not found")
        if f.file_type != "video":
            raise HTTPException(status_code=400, detail="实时监控需要视频文件")
        if not f.filepath or not os.path.exists(f.filepath):
            raise HTTPException(status_code=404, detail="视频文件在磁盘上不存在")
        return f.filepath
    if not req.source:
        raise HTTPException(status_code=400, detail="请提供 source（如 0 / rtsp://...）或 file_id")
    return req.source


@router.post("/start")
def start_monitor(
    project_id: int,
    req: StartMonitorRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if req.kind not in ("traffic", "lanes", "parking", "zone"):
        raise HTTPException(status_code=400, detail="kind 必须是 traffic / lanes / parking / zone")
    _check_engine()

    if req.camera:
        source = ""
        mode = "push"
    else:
        source = _resolve_source(project_id, req, user, db)
        mode = "pull"
        # 非项目内文件源（摄像头/RTSP/HTTP）先快速探测，避免“已启动”后才报错
        if req.file_id is None and not _probe_source(source):
            raise HTTPException(status_code=400, detail=f"无法打开视频源：{source}")

    cfg = {
        "imgsz": req.imgsz, "conf": req.conf, "every": req.every,
        "classes": req.classes, "iou": req.iou, "max_missed": req.max_missed,
        "align": req.align, "merge_riders": req.merge_riders,
        "park_speed": req.park_speed, "dwell_s": req.dwell_s,
        "lines": req.lines, "areas": req.areas, "zones": req.zones, "bubble": req.bubble,
    }

    from analytics import live
    try:
        session_id = live.start_session(source, req.kind, cfg, mode=mode, project_id=project_id)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"启动监控失败：{e}")
    return {"status": "started", "session_id": session_id}


@router.post("/{session_id}/stop")
def stop_monitor(
    project_id: int,
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    from analytics import live
    if not live.stop_session(session_id, project_id):
        raise HTTPException(status_code=404, detail="Session not found")
    return {"status": "stopped"}


@router.get("/{session_id}/frame")
def monitor_frame(
    project_id: int,
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    from analytics import live
    mon = live.get_session(session_id, project_id)
    if mon is None:
        raise HTTPException(status_code=404, detail="Session not found")
    data = mon.frame_bytes()
    if data is None:
        raise HTTPException(status_code=425, detail="Frame not ready")
    return Response(content=data, media_type="image/jpeg",
                    headers={"Cache-Control": "no-store"})


@router.get("/{session_id}/stats")
def monitor_stats(
    project_id: int,
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    from analytics import live
    mon = live.get_session(session_id, project_id)
    if mon is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return mon.stats()


@router.get("")
def list_monitors(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    from analytics import live
    return {"sessions": live.list_sessions(project_id)}


@router.websocket("/{session_id}/ws")
async def monitor_ws(websocket: WebSocket, project_id: int, session_id: str):
    """实时监控数据通道。

    * push 模式（浏览器摄像头）：客户端发 JPEG 帧，服务端回传标注帧 + 统计。
    * pull 模式（服务端视频源）：服务端持续推送标注帧 + 统计。
    """
    await websocket.accept()
    from analytics import live
    mon = live.get_session(session_id, project_id)
    if mon is None:
        await websocket.close(code=4404)
        return

    try:
        if mon.mode == "push":
            while True:
                data = await websocket.receive_bytes()
                annotated, stats = await run_in_threadpool(mon.feed_jpeg, data)
                if annotated is not None:
                    await websocket.send_bytes(annotated)
                await websocket.send_json(stats)
        else:
            last_stats = 0.0
            while True:
                fb = mon.frame_bytes()
                if fb is not None:
                    await websocket.send_bytes(fb)
                now = time.time()
                if now - last_stats >= 0.5:
                    await websocket.send_json(mon.stats())
                    last_stats = now
                await asyncio.sleep(0.1)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        pass
