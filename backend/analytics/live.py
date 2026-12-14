"""觅影 — 实时监控引擎（OpenCV 5 + YOLO26）。

把三种逐帧分析逻辑（交通计数 / 停车监控 / 安全区告警）改造成
持续运行的实时会话：从摄像头 / RTSP / HTTP / 本地视频读取，逐帧推理并在
后台线程维护「最新标注帧 + 最新统计」，供前端推送展示。

本模块仅在启动监控会话时才被导入（懒加载），因此不装 OpenCV 5 时觅影照常启动。
"""

import os
import time
import threading
import uuid
from collections import deque

import cv2
import numpy as np

from .ocv5_det import (
    COCO, Detector, IoUTracker, LineCounter, Zone, CameraAligner, to_ref,
    scaled, ui_scale, draw_box, draw_trail, draw_zone, draw_label, draw_panel, color_for, make_zone,
)
from .usecases import merge_riders, class_color
from .cn_text import class_cn

GREEN, RED, AMBER, WHITE = (80, 200, 60), (40, 40, 230), (0, 190, 255), (255, 255, 255)

# session_id -> LiveMonitor
_SESSIONS = {}
_SLOCK = threading.Lock()


def is_live_source(source):
    """摄像头序号 / rtsp / http(s) 视为直播源（不循环），本地文件循环播放。"""
    s = str(source)
    return s.isdigit() or s.startswith("rtsp://") or s.startswith("http://") or s.startswith("https://")


class LiveMonitor:
    def __init__(self, source, kind, cfg, mode="pull", project_id=None):
        self.source = source
        self.kind = kind
        self.cfg = dict(cfg or {})
        self.mode = mode  # pull=服务端视频源(摄像头/RTSP/文件)；push=浏览器摄像头推流
        self.project_id = project_id
        self.session_id = uuid.uuid4().hex[:12]

        self._lock = threading.Lock()
        self._running = False
        self._thread = None
        self._frame_jpeg = None
        self._stats = {"status": "starting", "type": kind}
        self._events = []
        self._fps = 0.0
        self._frames = 0
        self._error = None

        # 帧尺寸相关，打开视频源后初始化
        self.W = self.H = 0
        self.s = 1.0
        self._size_ready = False

        from .service import resolve_model_info
        model_path, model_size = resolve_model_info(self.cfg.get("imgsz"))
        self.cfg["imgsz"] = model_size
        self.detector = Detector(
            model_path, imgsz=model_size,
            conf=self.cfg.get("conf", 0.3), classes=self.cfg.get("classes"),
        )
        self.tracker = IoUTracker(
            iou_thr=self.cfg.get("iou", 0.25),
            max_missed=self.cfg.get("max_missed", 12),
            min_hits=3,
        )

    # ------------------------------------------------------------------ 生命周期
    def start(self):
        if self._running:
            return
        if self.mode == "push":
            # 浏览器摄像头模式：无服务端视频源，等待 feed_jpeg 推流
            with self._lock:
                self._stats["status"] = "running"
            self._running = True
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        with self._lock:
            self._stats["status"] = "stopped"

    def _loop(self):
        cap = cv2.VideoCapture(self.source)
        if not cap.isOpened():
            self._error = f"无法打开视频源: {self.source}"
            with self._lock:
                self._stats = {"status": "error", "error": self._error}
            self._running = False
            with _SLOCK:
                _SESSIONS.pop(self.session_id, None)
            return

        live = is_live_source(self.source)
        fps_in = cap.get(cv2.CAP_PROP_FPS) or 30
        self._init_geometry(int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                            int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), fps_in)

        every = max(1, int(self.cfg.get("every", 1)))
        idx = 0
        t_last = time.perf_counter()
        while self._running:
            ok, frame = cap.read()
            if not ok:
                if live:
                    break
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # 本地视频循环
                continue

            if idx % every == 0:
                t0 = time.perf_counter()
                try:
                    out = self.process_frame(frame, idx)
                except Exception as e:  # noqa: BLE001
                    self._error = str(e)
                    with self._lock:
                        self._stats["status"] = "error"
                        self._stats["error"] = str(e)
                    break

                self._frames += 1
                dt = time.perf_counter() - t0
                inst = 1.0 / (dt + 1e-6)
                self._fps = inst if self._fps == 0 else 0.85 * self._fps + 0.15 * inst

                ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 82])
                if ok:
                    with self._lock:
                        self._frame_jpeg = buf.tobytes()
                        self._stats["fps"] = round(self._fps, 1)
                        self._stats["frames"] = self._frames
                        self._stats["status"] = "running"

            idx += 1
            # 简单限流，避免占满 CPU（约 25fps 上限）
            elapsed = time.perf_counter() - t_last
            if elapsed < 0.04:
                time.sleep(0.04 - elapsed)
            t_last = time.perf_counter()

        cap.release()
        self._running = False
        with self._lock:
            self._stats["status"] = "ended"
        with _SLOCK:
            _SESSIONS.pop(self.session_id, None)

    def _ensure_geometry(self, frame):
        """首帧到达时按实际分辨率初始化几何（线与区域均为归一化坐标）。"""
        if not self._size_ready:
            self._init_geometry(frame.shape[1], frame.shape[0], fps_in=self.cfg.get("fps", 30))
            self._size_ready = True

    def process_frame(self, frame, idx):
        """处理一帧：懒初始化几何后调用对应模式逻辑。"""
        self._ensure_geometry(frame)
        return self.process(frame, idx)

    def feed_jpeg(self, jpeg_bytes):
        """push 模式：接收浏览器摄像头 JPEG，返回 (标注后JPEG字节, stats)。"""
        arr = np.frombuffer(jpeg_bytes, np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            return None, self.stats()

        t0 = time.perf_counter()
        try:
            out = self.process_frame(frame, self._frames)
        except Exception as e:  # noqa: BLE001
            self._error = str(e)
            with self._lock:
                self._stats["status"] = "error"
                self._stats["error"] = str(e)
            return None, self.stats()

        self._frames += 1
        dt = time.perf_counter() - t0
        inst = 1.0 / (dt + 1e-6)
        self._fps = inst if self._fps == 0 else 0.85 * self._fps + 0.15 * inst

        ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 82])
        annotated = buf.tobytes() if ok else None
        with self._lock:
            self._frame_jpeg = annotated
            self._stats["fps"] = round(self._fps, 1)
            self._stats["frames"] = self._frames
            self._stats["status"] = "running"
        return annotated, self.stats()

    # ------------------------------------------------------------------ 读取接口
    def frame_bytes(self):
        with self._lock:
            return self._frame_jpeg

    def stats(self):
        with self._lock:
            out = dict(self._stats)
            out["events"] = list(self._events[-200:])
            out["session_id"] = self.session_id
            return out

    def _set_stats(self, d):
        with self._lock:
            self._stats.update(d)

    def _emit(self, ev):
        with self._lock:
            self._events.append(ev)

    # ------------------------------------------------------------------ 几何初始化
    def _init_geometry(self, W, H, fps_in):
        self.W, self.H = W, H
        self.fps_in = fps_in
        self.s = ui_scale(np.zeros((max(H, 1), max(W, 1)), np.uint8))

        if self.kind == "traffic":
            self.counters = [
                LineCounter(scaled([ln["a"]], W, H)[0], scaled([ln["b"]], W, H)[0],
                            ln["name"], ln.get("anchor", "center"), ln.get("classes"))
                for ln in self.cfg.get("lines", [])
            ]
            self.labels = [ln.get("labels", ("in", "out")) for ln in self.cfg.get("lines", [])]
            self.aligner = None
        elif self.kind == "parking":
            self.areas = [dict(a, zone=Zone(scaled(a["pts"], W, H), a["name"]))
                          for a in self.cfg.get("areas", [])]
            self.aligner = None
            self.hist = {}
            self.window = max(3, int(fps_in))
            self.speed_thr = self.cfg.get("park_speed", 0.012) * W
            self.moving_state = {}
            self.area_hist = {}
            self.edge = 0.015 * W
        elif self.kind == "zone":
            self.zones = [make_zone(z, W, H, RED)
                          for z in self.cfg.get("zones", [])]
            self.bubble = self.cfg.get("bubble")
            self.dwell_need = self.cfg.get("dwell_s", 0.5)
            self.inside_since, self.alerted = {}, set()
            self.alert_count = 0
            self.max_in_zone = 0
        elif self.kind == "lanes":
            self.lanes = [make_zone(z, W, H, GREEN)
                          for z in self.cfg.get("zones", [])]

    # ------------------------------------------------------------------ 三种逐帧处理
    def process(self, frame, idx):
        if self.kind == "traffic":
            return self._process_traffic(frame, idx)
        if self.kind == "parking":
            return self._process_parking(frame, idx)
        if self.kind == "lanes":
            return self._process_lanes(frame, idx)
        return self._process_zone(frame, idx)

    def _process_traffic(self, frame, idx):
        s = self.s
        dets = self.detector(frame)
        Hc = None
        if self.cfg.get("align"):
            if self.aligner is None:
                self.aligner = CameraAligner(frame, motion=self.cfg.get("align_motion", "similarity"), boxes=dets)
            Hc = self.aligner.update(frame, dets)
        if self.cfg.get("merge_riders"):
            dets = merge_riders(dets)
        tracks = self.tracker.update(dets)
        for c in self.counters:
            c.update(tracks, Hc)

        for t in tracks:
            col = class_color(t.cls)
            draw_trail(frame, t.trail, col, s)
            draw_box(frame, t.box, col, class_cn(COCO[t.cls]), s * 0.85)
        for c, lab in zip(self.counters, self.labels):
            col = AMBER if c.flash > 0 else WHITE
            c.flash = max(0, c.flash - 1)
            ends = np.array([c.a, c.b]) if Hc is None else to_ref(np.linalg.inv(Hc), [c.a, c.b])
            a, b = tuple(ends[0].astype(int)), tuple(ends[1].astype(int))
            cv2.line(frame, a, b, (0, 0, 0), max(4, int(6 * s)), cv2.LINE_AA)
            cv2.line(frame, a, b, col, max(2, int(3 * s)), cv2.LINE_AA)
            draw_label(frame, f"{c.name}  进 {c.count_in} | 出 {c.count_out}",
                       (min(a[0], b[0]), min(a[1], b[1]) - 6), (40, 40, 40), s * 0.9)

        totals = {}
        for c in self.counters:
            for k, (i, o) in c.by_class.items():
                totals[k] = totals.get(k, 0) + i + o
        rows = [("交通计数（实时）", AMBER)]
        rows += [(f"{class_cn(k)} {v}", class_color(COCO.index(k))) for k, v in sorted(totals.items(), key=lambda kv: -kv[1])]
        rows += [f"总计 {sum(totals.values())}", (f"画面内 {len(tracks)}", (200, 200, 200))]
        draw_panel(frame, rows, (int(12 * s), int(12 * s)), s * 0.9)

        self._set_stats({
            "type": "traffic",
            "counts": {c.name: {"in": c.count_in, "out": c.count_out, "by_class": c.by_class} for c in self.counters},
            "totals": totals,
            "on_screen": len(tracks),
        })
        return frame

    def _process_parking(self, frame, idx):
        s = self.s
        dets = self.detector(frame)
        if self.aligner is None and self.cfg.get("align", True):
            self.aligner = CameraAligner(frame, motion="homography", boxes=dets)
        Hc = self.aligner.update(frame, dets) if self.aligner else np.eye(3)
        Hinv = np.linalg.inv(Hc)
        self.tracker.update(dets)
        tracks = [t for t in self.tracker.tracks if t.hits >= self.tracker.min_hits]

        parked, moving = [], []
        for t in tracks:
            g = to_ref(Hc, [t.foot - [0, (t.box[3] - t.box[1]) * 0.25]])[0]
            q = self.hist.setdefault(t.tid, deque(maxlen=self.window))
            cut = t.box[0] < self.edge or t.box[2] > self.W - self.edge or t.box[1] < self.edge or t.box[3] > self.H - self.edge
            if t.missed == 0 and not cut:
                q.append(g)
            if len(q) >= int(0.8 * self.window):
                pts = np.array(q)
                k = max(2, len(pts) // 4)
                speed = np.linalg.norm(np.median(pts[-k:], 0) - np.median(pts[:k], 0)) * self.fps_in / (len(pts) - k)
                was = self.moving_state.get(t.tid, False)
                self.moving_state[t.tid] = speed > (0.5 * self.speed_thr if was else self.speed_thr)
            (moving if self.moving_state.get(t.tid, False) else parked).append((t, g))

        counts = {}
        if self.areas:
            for a in self.areas:
                pts_now = to_ref(Hinv, a["zone"].pts).astype(np.int32)
                if self._visible_fraction(pts_now) < 0.5:
                    counts[a["name"]] = None
                    continue
                raw = sum(1 for _, g in parked if a["zone"].contains(g))
                recent = self.area_hist.setdefault(a["name"], deque(maxlen=max(3, int(self.fps_in // 2))))
                recent.append(raw)
                n = int(round(np.median(recent)))
                counts[a["name"]] = n
                cap = a.get("capacity")
                full = cap is not None and n >= cap
                col = RED if full else (GREEN if cap is None or n < 0.8 * cap else AMBER)
                label = f"{a['name']} {n} 辆" + (f"/{cap}" if cap else "")
                draw_zone(frame, Zone(pts_now, label, col), alpha=0.18, scale=s * 0.9)
        else:
            counts["停车总数"] = len(parked)

        for t, _ in parked:
            draw_box(frame, t.box, GREEN, None, s * 0.7, thickness=max(1, int((2 if t.missed == 0 else 1) * s)))
        for t, _ in moving:
            draw_trail(frame, t.trail, AMBER, s)
            draw_box(frame, t.box, AMBER, "移动", s * 0.8, thickness=max(2, int(3 * s)))

        rows = [("停车监控（实时）", AMBER)]
        rows += [f"{k} {v} 辆" if v is not None else (f"{k} 视野外", (150, 150, 150))
                 for k, v in counts.items()]
        rows += [(f"停车 {sum(v for v in counts.values() if v)} 辆", GREEN), (f"移动 {len(moving)} 辆", AMBER)]
        draw_panel(frame, rows, (int(12 * s), int(12 * s)), s * 0.9)

        self._set_stats({
            "type": "parking",
            "counts": counts,
            "parked": sum(v for v in counts.values() if v),
            "moving": len(moving),
        })
        return frame

    def _process_zone(self, frame, idx):
        s = self.s
        now = idx / self.fps_in
        tracks = self.tracker.update(self.detector(frame))
        vehicles = self._bubble_zones(tracks)
        people = [t for t in tracks if COCO[t.cls] == "person"]

        def is_operator(p):
            for v, _ in vehicles:
                ix = max(0, min(p.box[2], v.box[2]) - max(p.box[0], v.box[0]))
                iy = max(0, min(p.box[3], v.box[3]) - max(p.box[1], v.box[1]))
                if ix * iy > 0.6 * (p.box[2] - p.box[0]) * (p.box[3] - p.box[1]):
                    return True
            return False

        hot = set()
        in_zone_now = 0
        all_zones = [(None, z) for z in self.zones] + vehicles
        for p in people:
            if is_operator(p):
                draw_box(frame, p.box, (150, 150, 150), "操作员", s * 0.75)
                continue
            zname = next((z.name for v, z in all_zones if z.contains(p.foot)), None)
            if zname:
                in_zone_now += 1
                key = (p.tid, zname.split(" #")[0])
                self.inside_since.setdefault(key, now)
                dwell = now - self.inside_since[key]
                if dwell >= self.dwell_need:
                    hot.add(zname)
                    if key not in self.alerted:
                        self.alerted.add(key)
                        self.alert_count += 1
                        self._emit({"time_s": round(now, 2), "track_id": p.tid, "zone": key[1], "event": "ALERT", "dwell": round(dwell, 1)})
                col = RED if dwell >= self.dwell_need else AMBER
                draw_box(frame, p.box, col, f"人员 {dwell:.1f}秒", s * 0.85, thickness=max(2, int(3 * s)))
            else:
                draw_box(frame, p.box, GREEN, "人员", s * 0.85)
            cv2.circle(frame, tuple(p.foot.astype(int)), max(3, int(4 * s)), WHITE, -1, cv2.LINE_AA)
        self.max_in_zone = max(self.max_in_zone, in_zone_now)

        pulse = 0.25 + 0.2 * (np.sin(idx * 0.6) + 1) / 2
        for v, z in all_zones:
            draw_zone(frame, z, alpha=pulse if z.name in hot else 0.15,
                      color=RED if z.name in hot else z.color, scale=s * 0.9)
            if v is not None:
                draw_box(frame, v.box, AMBER, class_cn(COCO[v.cls]), s * 0.8)

        if hot:
            status = (f"告警：{'、'.join(sorted(hot))}", RED)
        else:
            status = ("安全", GREEN)
        rows = [("安全区监控（实时）", AMBER), status,
                f"区域内 {in_zone_now} 人", f"累计告警 {self.alert_count} 次"]
        draw_panel(frame, rows, (int(12 * s), int(12 * s)), s * 0.9)
        if hot:
            cv2.rectangle(frame, (0, 0), (self.W - 1, self.H - 1), RED, max(4, int(8 * s)))

        self._set_stats({
            "type": "zone",
            "in_zone_now": in_zone_now,
            "alerts": self.alert_count,
            "max_in_zone": self.max_in_zone,
            "hot": sorted(hot),
        })
        return frame

    def _process_lanes(self, frame, idx):
        """实时车道计数：逐帧统计每个车道区域内的车辆数。"""
        s = self.s
        dets = self.detector(frame)
        counts = {}
        for d in dets:
            foot = ((d[0] + d[2]) / 2, d[3])
            for z in self.lanes:
                if z.contains(foot):
                    cls = COCO[int(d[5])]
                    counts.setdefault(z.name, {})
                    counts[z.name][cls] = counts[z.name].get(cls, 0) + 1
                    break
        for z in self.lanes:
            n = sum(counts.get(z.name, {}).values())
            draw_zone(frame, Zone(z.pts, f"{z.name}: {n}", GREEN), alpha=0.15, scale=s * 0.9)
        for d in dets:
            draw_box(frame, d[:4], class_color(int(d[5])), None, s * 0.7, thickness=max(1, int(2 * s)))

        rows = [("车道计数（实时）", AMBER)]
        for z in self.lanes:
            c = counts.get(z.name, {})
            detail = ", ".join(f"{class_cn(k)} {v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1]))
            rows.append(f"{z.name} {sum(c.values())}  {detail}")
        rows.append((f"总计 {len(dets)}", (200, 200, 200)))
        draw_panel(frame, rows, (int(12 * s), int(12 * s)), s * 0.9)

        totals = {z.name: sum(counts.get(z.name, {}).values()) for z in self.lanes}
        self._set_stats({
            "type": "lanes",
            "counts": totals,
            "total": len(dets),
        })
        return frame

    def _bubble_zones(self, tracks):
        if not self.bubble:
            return []
        out = []
        for t in tracks:
            if COCO[t.cls] != self.bubble.get("cls"):
                continue
            x1, y1, x2, y2 = t.box
            m = self.bubble.get("margin", 0.5) * (x2 - x1)
            cx, cy = (x1 + x2) / 2, y2 - (y2 - y1) * 0.1
            ax_, ay_ = (x2 - x1) / 2 + m, (y2 - y1) * 0.15 + m * self.bubble.get("depth_ratio", 0.25)
            pts = cv2.ellipse2Poly((int(cx), int(cy)), (int(ax_), int(ay_)), 0, 0, 360, 10)
            out.append((t, Zone(pts, f"{self.bubble.get('name', '安全气泡')}", AMBER)))
        return out

    def _visible_fraction(self, pts, step=8):
        area = cv2.contourArea(pts.astype(np.float32))
        if area < 1:
            return 0.0
        mask = np.zeros((self.H // step + 1, self.W // step + 1), np.uint8)
        cv2.fillPoly(mask, [(pts // step).astype(np.int32)], 1)
        return min(1.0, float(mask.sum()) * step * step / area)


# --------------------------------------------------------------------------- 会话管理
def start_session(source, kind, cfg, mode="pull", project_id=None):
    """启动一个监控会话，返回 session_id。

    mode: pull=服务端视频源(摄像头/RTSP/文件)；push=浏览器摄像头推流。
    """
    mon = LiveMonitor(source, kind, cfg, mode=mode, project_id=project_id)
    mon.start()
    with _SLOCK:
        _SESSIONS[mon.session_id] = mon
    return mon.session_id


def stop_session(session_id, project_id=None):
    with _SLOCK:
        mon = _SESSIONS.get(session_id)
    if mon and project_id is not None and str(mon.project_id) != str(project_id):
        return False
    if mon:
        mon.stop()
        with _SLOCK:
            _SESSIONS.pop(session_id, None)
        return True
    return False


def get_session(session_id, project_id=None):
    with _SLOCK:
        mon = _SESSIONS.get(session_id)
    if mon and project_id is not None and str(mon.project_id) != str(project_id):
        return None
    return mon


def list_sessions(project_id=None):
    with _SLOCK:
        items = list(_SESSIONS.items())
    if project_id is not None:
        items = [(s, m) for s, m in items if str(m.project_id) == str(project_id)]
    return [{"session_id": s, "kind": m.kind, "source": str(m.source), **m.stats()}
            for s, m in items]
