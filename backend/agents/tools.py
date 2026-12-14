"""觅影 — 智能体工具层。

把现有 videorag / analytics 能力薄封装为 OpenAI Function Calling 工具。
所有工具在函数内部懒加载依赖，避免影响主程序启动；工具侧严格校验参数归属。
"""

import os
import json
import threading

# --------------------------------------------------------------------------- 工具 schema
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_text",
            "description": "用自然语言在已索引的图片/视频中检索相似内容。例如“找红色的杯子”“找有人站在门口的画面”。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "检索短语"},
                    "top_k": {"type": "integer", "description": "返回条数，默认 5，最大 20"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_files",
            "description": "列出当前项目的所有文件（含 id、名称、类型、是否已索引）。分析/监控需要先从此获取 file_id。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "index_status",
            "description": "查询当前项目的索引状态（文件总数、已索引数、检测区域数）。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_index",
            "description": "对当前项目所有未索引文件执行增量索引（异步任务，返回 job_id）。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_analysis_job",
            "description": "查询智能分析任务的状态与结果（传入 job_id）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "分析任务 job_id"},
                },
                "required": ["job_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_traffic",
            "description": "对项目内视频做交通计数分析（按计数线统计通行量）。lines 为归一化 0~1 坐标的线段数组，例如 [{\"name\":\"大门\",\"a\":[0.2,0.5],\"b\":[0.8,0.5]}]。若用户未指定线，请先询问或提示其到「智能分析」页可视化绘制。",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "integer", "description": "视频文件 id（从 list_files 获取）"},
                    "lines": {"type": "array", "description": "计数线数组（归一化坐标）"},
                    "imgsz": {"type": "integer", "description": "模型尺寸 640 或 960，默认 640"},
                },
                "required": ["file_id", "lines"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_parking",
            "description": "对项目内视频做停车监控分析（统计各停车区域车辆数）。areas 为归一化坐标的多边形数组，例如 [{\"name\":\"A区\",\"pts\":[[0,0],[1,0],[1,1],[0,1]]}]。",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "integer", "description": "视频文件 id"},
                    "areas": {"type": "array", "description": "停车区域多边形数组（归一化坐标）"},
                    "imgsz": {"type": "integer", "description": "默认 960"},
                },
                "required": ["file_id", "areas"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "analyze_zone",
            "description": "对项目内视频做安全区告警分析（区域内人员驻留告警）。zones 为归一化坐标多边形数组。",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_id": {"type": "integer", "description": "视频文件 id"},
                    "zones": {"type": "array", "description": "警戒区域多边形数组（归一化坐标）"},
                    "dwell_s": {"type": "number", "description": "驻留告警阈值秒，默认 0.5"},
                },
                "required": ["file_id", "zones"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_monitors",
            "description": "列出当前项目的活动实时监控会话（含 session_id、类型、状态）。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_monitor_stats",
            "description": "查询某个实时监控会话的实时统计与事件（需要 session_id）。",
            "parameters": {
                "type": "object",
                "properties": {"session_id": {"type": "string", "description": "监控会话 session_id"}},
                "required": ["session_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "stop_monitor",
            "description": "停止某个实时监控会话（需要 session_id）。",
            "parameters": {
                "type": "object",
                "properties": {"session_id": {"type": "string"}},
                "required": ["session_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "start_monitor",
            "description": "启动实时监控会话。source 为摄像头序号(0)/rtsp://.../http(s)://，或用 file_id 指定项目内视频。lines/areas/zones 为归一化坐标几何，若用户未提供，请先引导其到「实时监控」页可视化绘制。",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "description": "traffic / parking / zone"},
                    "source": {"type": "string", "description": "0 或 rtsp://... 或 http(s)://"},
                    "file_id": {"type": "integer", "description": "项目内视频 file_id（与 source 二选一）"},
                    "lines": {"type": "array", "description": "计数线（traffic）"},
                    "areas": {"type": "array", "description": "停车区域（parking）"},
                    "zones": {"type": "array", "description": "警戒区域（zone）"},
                    "dwell_s": {"type": "number"},
                },
                "required": ["kind"],
            },
        },
    },
]


# --------------------------------------------------------------------------- 工具实现
def _get_project_file(ctx, file_id: int):
    from models import ProjectFile
    f = ctx.db.query(ProjectFile).filter(
        ProjectFile.id == file_id, ProjectFile.project_id == ctx.project_id
    ).first()
    if not f:
        raise ValueError(f"文件 {file_id} 不存在或不属于当前项目")
    return f


def _tool_search_text(ctx, args):
    from routes.index_routes import _get_rag
    rag = _get_rag(ctx.project_id, ctx.db)
    if rag.count() == 0:
        return {"ok": True, "message": "项目尚未索引任何内容，请先上传文件并执行索引。", "results": []}
    top_k = max(1, min(int(args.get("top_k", 5)), 20))
    results = rag.query(text=str(args.get("query", "")), top_k=top_k)
    return {
        "ok": True,
        "count": len(results),
        "results": [
            {
                "filename": os.path.basename(r.get("image_path", "")),
                "label": r.get("label", ""),
                "score": r.get("score", 0),
                "timestamp": r.get("timestamp", ""),
                "ocr_text": (r.get("ocr_text") or "")[:80],
            }
            for r in results
        ],
    }


def _tool_list_files(ctx, args):
    from models import ProjectFile
    files = ctx.db.query(ProjectFile).filter(ProjectFile.project_id == ctx.project_id).all()
    return {
        "ok": True,
        "count": len(files),
        "files": [
            {"id": f.id, "filename": f.filename, "type": f.file_type, "indexed": bool(f.indexed)}
            for f in files
        ],
    }


def _tool_index_status(ctx, args):
    from models import ProjectFile
    from routes.index_routes import _rag_instances
    files = ctx.db.query(ProjectFile).filter(ProjectFile.project_id == ctx.project_id).all()
    total = len(files)
    indexed = sum(1 for f in files if f.indexed)
    regions = 0
    rag = _rag_instances.get(ctx.project_id)
    if rag is not None:
        regions = rag.count()
    return {
        "ok": True,
        "total_files": total,
        "indexed_files": indexed,
        "unindexed_files": total - indexed,
        "regions": regions,
    }


def _tool_run_index(ctx, args):
    from models import ProjectFile
    from routes.index_routes import _new_job, _run_job_wrapped, _run_index_job, _JOB_SEM
    pending = ctx.db.query(ProjectFile).filter(
        ProjectFile.project_id == ctx.project_id, ProjectFile.indexed == 0
    ).count()
    if pending == 0:
        return {"ok": True, "message": "没有待索引的新文件"}
    if not _JOB_SEM.acquire(blocking=False):
        return {"ok": False, "error": "并发索引任务过多，请稍后再试"}
    job_id = _new_job(ctx.project_id, "run")
    threading.Thread(target=_run_job_wrapped, args=(_run_index_job, job_id, ctx.project_id), daemon=True).start()
    return {"ok": True, "job_id": job_id, "pending_files": pending, "message": "索引已启动"}


def _tool_get_analysis_job(ctx, args):
    from analytics import service
    job = service.get_job(str(args.get("job_id", "")))
    if job is None or str(job.get("project_id")) != str(ctx.project_id):
        return {"ok": False, "error": "任务不存在或不属于当前项目"}
    return {"ok": True, "job": job}


def _drawing_guide(kind_label: str, tab: str, file_hint: str = "") -> dict:
    """几何类任务需要用户先在画面上绘制，返回统一引导话术（而非报错）。"""
    hint = f"（视频：{file_hint}）" if file_hint else ""
    return {
        "ok": True,
        "needs_drawing": True,
        "message": (
            f"{kind_label}需要先在画面上绘制几何图形{hint}，无法用文字直接描述坐标。"
            f"请到「{tab}」页选择视频后点击「绘制线/区域」，画完再开始。"
        ),
    }


def _start_analysis(ctx, kind, args):
    from analytics import service
    f = _get_project_file(ctx, int(args.get("file_id", 0)))
    if f.file_type != "video":
        raise ValueError("该分析需要视频文件")

    kind_label = {"traffic": "交通计数", "parking": "停车监控", "zone": "安全区告警"}[kind]
    cfg = {
        "video": f.filepath,
        "imgsz": int(args.get("imgsz", 960 if kind == "parking" else 640)),
        "conf": 0.3,
    }
    if kind == "traffic":
        lines = args.get("lines")
        if not lines:
            return _drawing_guide(kind_label, "智能分析", f.filename)
        cfg["lines"] = lines
    elif kind == "parking":
        areas = args.get("areas")
        if not areas:
            return _drawing_guide(kind_label, "智能分析", f.filename)
        cfg["areas"] = areas
    else:
        zones = args.get("zones")
        if not zones:
            return _drawing_guide(kind_label, "智能分析", f.filename)
        cfg["zones"] = zones
        cfg["dwell_s"] = float(args.get("dwell_s", 0.5))

    job_id = service.start_job(ctx.project_id, kind, cfg)
    return {"ok": True, "job_id": job_id, "message": "分析已启动"}


def _tool_list_monitors(ctx, args):
    from analytics import live
    sessions = live.list_sessions(ctx.project_id)
    return {"ok": True, "count": len(sessions), "sessions": sessions}


def _tool_get_monitor_stats(ctx, args):
    from analytics import live
    sid = str(args.get("session_id", ""))
    mon = live.get_session(sid, ctx.project_id)
    if mon is None:
        return {"ok": False, "error": "会话不存在或不属于当前项目"}
    return {"ok": True, "stats": mon.stats()}


def _tool_stop_monitor(ctx, args):
    from analytics import live
    sid = str(args.get("session_id", ""))
    if live.stop_session(sid, ctx.project_id):
        return {"ok": True, "message": "监控已停止"}
    return {"ok": False, "error": "会话不存在或不属于当前项目"}


def _tool_start_monitor(ctx, args):
    from analytics import live, service
    service.check_ready()
    kind = str(args.get("kind", ""))
    if kind not in ("traffic", "parking", "zone"):
        return {"ok": False, "error": "kind 必须是 traffic / parking / zone"}

    cfg = {
        "imgsz": int(args.get("imgsz", 640)),
        "conf": float(args.get("conf", 0.3)),
        "every": int(args.get("every", 1)),
    }
    kind_label = {"traffic": "交通计数", "parking": "停车监控", "zone": "安全区告警"}[kind]
    if kind == "traffic":
        lines = args.get("lines")
        if not lines:
            return _drawing_guide(kind_label, "实时监控")
        cfg["lines"] = lines
    elif kind == "parking":
        areas = args.get("areas")
        if not areas:
            return _drawing_guide(kind_label, "实时监控")
        cfg["areas"] = areas
    else:
        zones = args.get("zones")
        if not zones:
            return _drawing_guide(kind_label, "实时监控")
        cfg["zones"] = zones
        cfg["dwell_s"] = float(args.get("dwell_s", 0.5))

    file_id = args.get("file_id")
    if file_id is not None:
        f = _get_project_file(ctx, int(file_id))
        if f.file_type != "video":
            return {"ok": False, "error": "监控需要视频文件"}
        source = f.filepath
    else:
        source = str(args.get("source", "")).strip()
        if not source:
            return {"ok": False, "error": "请提供 source（如 0 / rtsp://...）或 file_id"}

    session_id = live.start_session(source, kind, cfg, project_id=ctx.project_id)
    return {"ok": True, "session_id": session_id, "message": "监控已启动"}


_EXECUTORS = {
    "search_text": _tool_search_text,
    "list_files": _tool_list_files,
    "index_status": _tool_index_status,
    "run_index": _tool_run_index,
    "get_analysis_job": _tool_get_analysis_job,
    "analyze_traffic": lambda ctx, a: _start_analysis(ctx, "traffic", a),
    "analyze_parking": lambda ctx, a: _start_analysis(ctx, "parking", a),
    "analyze_zone": lambda ctx, a: _start_analysis(ctx, "zone", a),
    "list_monitors": _tool_list_monitors,
    "get_monitor_stats": _tool_get_monitor_stats,
    "stop_monitor": _tool_stop_monitor,
    "start_monitor": _tool_start_monitor,
}


def execute_tool(name: str, args: dict, ctx) -> dict:
    """执行工具，返回统一结构 {"ok": bool, ...}。"""
    fn = _EXECUTORS.get(name)
    if fn is None:
        return {"ok": False, "error": f"未知工具：{name}"}
    try:
        return fn(ctx, args or {})
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)[:300]}
