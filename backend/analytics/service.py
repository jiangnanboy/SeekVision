"""觅影 — 分析服务：OpenCV 5 依赖校验、模型发现、异步任务管理。

设计要点
    * OpenCV 5 与 ocv5_det/usecases 均在此模块内部懒加载，保证觅影主程序
      在未安装 opencv-python==5.x 时仍可正常启动。
    * 分析为 CPU 密集任务（视频逐帧推理），用线程 + 内存字典实现异步，
      前端通过 job_id 轮询状态。
"""

import os
import threading
import uuid
import time
import json

from config import ANALYTICS_DIR, ANALYTICS_MODEL_DIR

# job_id -> job dict；线程安全由 _LOCK 保护
_JOBS = {}
_LOCK = threading.Lock()

# 并发分析任务上限（视频逐帧推理 CPU 密集，防止无限开线程）
_MAX_ANALYTICS_JOBS = int(os.getenv("MAX_ANALYTICS_JOBS", "2"))
_JOB_SEM = threading.BoundedSemaphore(_MAX_ANALYTICS_JOBS)

_ENGINE = None  # 缓存已导入的 usecases 模块（懒加载）


# --------------------------------------------------------------------------- 依赖与模型
def _load_engine():
    """校验 OpenCV 5 + 模型，返回 usecases 模块。失败抛 RuntimeError。"""
    global _ENGINE
    if _ENGINE is not None:
        return _ENGINE

    try:
        import cv2
    except Exception as e:
        raise RuntimeError(f"OpenCV 不可用：{e}")

    if not hasattr(cv2.dnn, "ENGINE_NEW"):
        raise RuntimeError(
            "当前 OpenCV 版本缺少新 DNN 引擎（cv2.dnn.ENGINE_NEW）。"
            "分析功能需要 OpenCV 5，请安装：pip install opencv-python==5.0.0.93"
        )

    models = list_models()
    if not models:
        raise RuntimeError(
            f"未找到 YOLO26 ONNX 模型（目录 {ANALYTICS_MODEL_DIR}）。"
            "请先运行：python backend/analytics/export_models.py"
        )

    try:
        from . import usecases
    except Exception as e:
        raise RuntimeError(f"分析引擎加载失败：{e}")

    _ENGINE = usecases
    return _ENGINE


def check_ready():
    """快速自检；就绪返回可用模型列表，否则抛 RuntimeError。"""
    _load_engine()
    return list_models()


def list_models():
    """扫描 models 目录，返回 [(size, abs_path), ...]，按 size 升序。"""
    out = []
    if os.path.isdir(ANALYTICS_MODEL_DIR):
        for name in sorted(os.listdir(ANALYTICS_MODEL_DIR)):
            if not name.lower().endswith(".onnx"):
                continue
            base = name[:-5]  # 去掉 .onnx
            size = None
            for part in base.split("_"):
                if part.isdigit():
                    size = int(part)
            out.append((size or 0, os.path.join(ANALYTICS_MODEL_DIR, name)))
    return sorted(out, key=lambda x: x[0])


def resolve_model_info(imgsz=None):
    """返回 (模型路径, 模型尺寸)。优先匹配 imgsz，否则取最大可用尺寸。"""
    models = list_models()
    if not models:
        raise RuntimeError("未找到任何 ONNX 模型")
    if imgsz:
        for size, path in models:
            if size == int(imgsz):
                return path, size
    size, path = models[-1]  # 默认取最大尺寸（960 优先于 640）
    return path, size


def resolve_model(imgsz=None):
    """仅返回模型路径（兼容旧调用）。"""
    return resolve_model_info(imgsz)[0]


def output_url(local_path):
    """把 backend/data/analytics 下的本地路径转成 /analytics/... Web URL。"""
    rel = os.path.relpath(local_path, ANALYTICS_DIR)
    return "/analytics/" + rel.replace(os.sep, "/")


def build_detector(imgsz=None, conf=0.25, classes=None):
    """构造一个 OpenCV 5 Detector，并返回 (detector, 模型尺寸)。"""
    _load_engine()
    from .ocv5_det import Detector
    model_path, model_size = resolve_model_info(imgsz)
    det = Detector(model_path, imgsz=model_size, conf=conf, classes=classes)
    return det, model_size


def run_image_analysis(kind, image_path, out_path, geometry, imgsz=None, conf=0.25,
                       classes=None, tiles=None, merge=False, anchor="footprint"):
    """运行单张图片分析（同步，适合图片场景）。

    kind: "count"(分区计数) | "parking"(停车计数) | "zone"(区域人员告警)
    geometry: 分区/警戒区列表（归一化坐标）
    返回可 JSON 化的结果字典；标注图写到 out_path。
    """
    _load_engine()
    from . import usecases
    det, _ = build_detector(imgsz, conf, classes)

    if kind == "count":
        counts, outside, dets = usecases.count_image(
            image_path, out_path, geometry, det, tiles=tiles, merge=merge, anchor=anchor)
        return {"counts": counts, "outside": int(outside), "total_objects": int(len(dets))}
    if kind == "parking":
        counts, total = usecases.parking_image(image_path, out_path, geometry, det, tiles=tiles)
        return {"counts": counts, "total_vehicles": int(total)}
    if kind == "zone":
        inside, people = usecases.zone_image(image_path, out_path, geometry, det, tiles=tiles)
        return {"inside": inside, "people": int(people)}
    raise ValueError(f"未知图片分析类型: {kind}")


# --------------------------------------------------------------------------- JSON 安全化
def _jsonable(obj):
    import numpy as np

    if obj is None or isinstance(obj, (str, bool, int, float)):
        return obj
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_jsonable(v) for v in obj]
    return str(obj)


def _transcode_to_h264(src):
    """把 OpenCV 写的 mp4v 视频就地转成浏览器可播的 H.264。

    浏览器 <video> 不支持 OpenCV 默认的 mp4v（MPEG-4 Part 2）编码，导致黑屏；
    用 imageio-ffmpeg 自带的 ffmpeg 转成 H.264（libx264）。转码失败时保留原文件。
    """
    try:
        import subprocess
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        tmp = src + ".h264.mp4"
        cmd = [
            ffmpeg, "-y", "-i", src,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp,
        ]
        subprocess.run(cmd, check=True, capture_output=True, timeout=1800)
        os.replace(tmp, src)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[Analytics] H.264 转码失败，保留原始 mp4v：{e}")
        return False


# --------------------------------------------------------------------------- 任务
def start_job(project_id, kind, cfg):
    """启动分析任务。

    kind: "traffic" | "parking" | "zone"
    cfg:  已经包含 "video"（输入视频绝对路径）及其它用例参数；
          本函数负责补齐 model / out / csv / chart / snapshots 等输出项。
    """
    fn_map = {
        "traffic": "count_traffic",
        "parking": "monitor_parking",
        "zone": "zone_alert",
        "lanes": "count_lanes",
    }
    if kind not in fn_map:
        raise ValueError(f"未知分析类型: {kind}")

    usecases = _load_engine()  # 缺失依赖/模型时在这里抛出，前端可即时提示

    if not _JOB_SEM.acquire(blocking=False):
        raise RuntimeError("并发分析任务过多，请稍后再试")

    job_id = uuid.uuid4().hex[:12]
    job_dir = os.path.join(ANALYTICS_DIR, str(project_id), job_id)
    os.makedirs(job_dir, exist_ok=True)

    cfg = dict(cfg)
    model_path, model_size = resolve_model_info(cfg.get("imgsz"))
    cfg["model"] = model_path
    cfg["imgsz"] = model_size  # 与 ONNX 固定输入保持一致
    cfg["out"] = os.path.join(job_dir, "result.mp4")
    if kind == "traffic":
        cfg.setdefault("csv", os.path.join(job_dir, "events.csv"))
    if kind == "parking":
        cfg.setdefault("chart", os.path.join(job_dir, "occupancy.png"))
    if kind == "zone":
        cfg.setdefault("csv", os.path.join(job_dir, "events.csv"))
        cfg.setdefault("snapshots", os.path.join(job_dir, "snapshots"))

    job = {
        "id": job_id,
        "project_id": project_id,
        "kind": kind,
        "status": "running",
        "created_at": time.time(),
        "started_at": None,
        "finished_at": None,
        "error": None,
        "result": None,
        "cancel_event": threading.Event(),
        "progress": {"processed": 0, "total": 0},
    }

    with _LOCK:
        _JOBS[job_id] = job

    threading.Thread(target=_run_wrapped, args=(job_id, kind, cfg), daemon=True).start()
    return job_id


def _run_wrapped(job_id, kind, cfg):
    """线程包装：任务结束后释放并发信号量。"""
    try:
        _run(job_id, kind, cfg)
    finally:
        _JOB_SEM.release()


def _run(job_id, kind, cfg):
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return
        job["started_at"] = time.time()
        cancel_event = job["cancel_event"]

    # 注入取消标志与进度回调（usecases 内部通过 cfg 读取）
    cfg = dict(cfg)
    cfg["cancel_event"] = cancel_event
    cfg["progress_cb"] = lambda p, t: _update_progress(job_id, p, t)

    try:
        from . import usecases
        fn = getattr(usecases, {
            "traffic": "count_traffic",
            "parking": "monitor_parking",
            "zone": "zone_alert",
            "lanes": "count_lanes",
        }[kind])
        raw = fn(cfg)

        # 把 OpenCV 写的 mp4v 转成浏览器可播的 H.264（黑屏问题）
        if not cancel_event.is_set() and os.path.exists(cfg["out"]):
            _transcode_to_h264(cfg["out"])

        # 归一化输出（去掉 numpy 类型 / tuple），并附加 Web 可访问的产物路径
        rel_root = os.path.relpath(os.path.dirname(cfg["out"]), ANALYTICS_DIR)
        url_base = "/analytics/" + rel_root.replace(os.sep, "/")

        outputs = {"video_url": url_base + "/result.mp4"}
        if kind in ("traffic", "zone") and cfg.get("csv") and os.path.exists(cfg["csv"]):
            outputs["csv_url"] = url_base + "/events.csv"
        if kind == "parking" and cfg.get("chart") and os.path.exists(cfg["chart"]):
            outputs["chart_url"] = url_base + "/occupancy.png"
        if kind == "zone" and cfg.get("snapshots") and os.path.isdir(cfg["snapshots"]):
            snaps = sorted(os.listdir(cfg["snapshots"]))
            outputs["snapshots"] = [url_base + "/snapshots/" + s for s in snaps]

        with _LOCK:
            job = _JOBS.get(job_id)
            if job is not None:
                if cancel_event.is_set():
                    job["status"] = "cancelled"
                else:
                    job["status"] = "done"
                    job["result"] = {"outputs": outputs, "data": _jsonable(raw)}
                job["finished_at"] = time.time()
    except Exception as e:  # noqa: BLE001
        with _LOCK:
            job = _JOBS.get(job_id)
            if job is not None:
                job["status"] = "cancelled" if cancel_event.is_set() else "error"
                job["finished_at"] = time.time()
                if not cancel_event.is_set():
                    job["error"] = str(e)


def _update_progress(job_id, processed, total):
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is not None:
            job["progress"] = {"processed": int(processed), "total": int(total)}


def cancel_job(job_id):
    """请求取消运行中的分析任务。返回是否成功。"""
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return False
        if job.get("status") != "running":
            return False
        job["cancel_event"].set()
        job["status"] = "cancelling"
        return True


def get_job(job_id):
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return None
        # 返回浅拷贝，避免外部修改内部状态
        out = dict(job)
        out.pop("created_at", None)
        out.pop("cancel_event", None)
        out["progress"] = dict(job.get("progress") or {})
        if out.get("status") == "running" and out.get("started_at"):
            out["elapsed"] = round(time.time() - out["started_at"], 1)
        return out


def list_jobs(project_id=None):
    with _LOCK:
        jobs = list(_JOBS.values())
    if project_id is not None:
        jobs = [j for j in jobs if j.get("project_id") == int(project_id)]
    return [
        {
            "id": j["id"], "kind": j["kind"], "status": j["status"],
            "error": j["error"], "result": j["result"],
        }
        for j in jobs
    ]
