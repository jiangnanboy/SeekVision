"""中文文字渲染工具。

OpenCV 的 putText 不支持中文，这里用 PIL + 系统中文字体把中文叠加到
OpenCV BGR 图像上，并对静态文字做缓存，避免逐帧重复渲染。
"""

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",       # 微软雅黑
    "C:/Windows/Fonts/simhei.ttf",     # 黑体
    "C:/Windows/Fonts/simsun.ttc",     # 宋体
    "C:/Windows/Fonts/simkai.ttf",     # 楷体
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _find_font():
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


FONT_PATH = _find_font()
_font_cache = {}
_patch_cache = {}

# 常见 COCO 类别 -> 中文
CLASS_CN = {
    "person": "人员", "bicycle": "自行车", "car": "轿车", "motorcycle": "摩托车",
    "airplane": "飞机", "bus": "公交车", "train": "火车", "truck": "卡车", "boat": "船",
    "traffic light": "红绿灯", "fire hydrant": "消防栓", "stop sign": "停车标志",
    "parking meter": "停车计时器", "bench": "长椅", "bird": "鸟", "cat": "猫", "dog": "狗",
    "horse": "马", "sheep": "羊", "cow": "牛", "elephant": "大象", "bear": "熊",
    "zebra": "斑马", "giraffe": "长颈鹿", "backpack": "背包", "umbrella": "雨伞",
    "handbag": "手提包", "tie": "领带", "suitcase": "行李箱", "frisbee": "飞盘",
    "skis": "滑雪板", "snowboard": "单板", "sports ball": "球", "kite": "风筝",
    "baseball bat": "球棒", "baseball glove": "手套", "skateboard": "滑板",
    "surfboard": "冲浪板", "tennis racket": "球拍", "bottle": "瓶子", "wine glass": "酒杯",
    "cup": "杯子", "fork": "叉子", "knife": "刀", "spoon": "勺子", "bowl": "碗",
    "banana": "香蕉", "apple": "苹果", "sandwich": "三明治", "orange": "橙子",
    "broccoli": "西兰花", "carrot": "胡萝卜", "hot dog": "热狗", "pizza": "披萨",
    "donut": "甜甜圈", "cake": "蛋糕", "chair": "椅子", "couch": "沙发",
    "potted plant": "盆栽", "bed": "床", "dining table": "餐桌", "toilet": "马桶",
    "tv": "电视", "laptop": "笔记本", "mouse": "鼠标", "remote": "遥控器",
    "keyboard": "键盘", "cell phone": "手机", "microwave": "微波炉", "oven": "烤箱",
    "toaster": "烤面包机", "sink": "水槽", "refrigerator": "冰箱", "book": "书",
    "clock": "时钟", "vase": "花瓶", "scissors": "剪刀", "teddy bear": "泰迪熊",
    "hair drier": "吹风机", "toothbrush": "牙刷", "whole_image": "整图",
}


def class_cn(name):
    return CLASS_CN.get(name, name)


def _font(size_px):
    if FONT_PATH is None:
        return None
    size_px = max(10, int(size_px))
    f = _font_cache.get(size_px)
    if f is None:
        try:
            f = ImageFont.truetype(FONT_PATH, size_px)
        except Exception:
            f = None
        _font_cache[size_px] = f
    return f


def text_wh(text, size_px):
    font = _font(size_px)
    if font is None:
        return len(str(text)) * size_px, size_px
    dummy = Image.new("RGB", (8, 8))
    d = ImageDraw.Draw(dummy)
    bbox = d.textbbox((0, 0), str(text), font=font)
    return bbox[2] - bbox[0] + 2, bbox[3] - bbox[1] + 6


def _render(text, size_px, color, bg=None):
    """渲染文字为 RGBA patch（带缓存）。"""
    key = (str(text), int(size_px), tuple(color), tuple(bg) if bg is not None else None)
    p = _patch_cache.get(key)
    if p is not None:
        return p
    font = _font(size_px)
    if font is None:
        return None
    tw, th = text_wh(text, size_px)
    pad = 4
    w, h = tw + pad * 2, th + pad * 2
    patch = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(patch)
    if bg is not None:
        d.rectangle([0, 0, w - 1, h - 1], fill=(int(bg[0]), int(bg[1]), int(bg[2]), 255))
    d.text((pad, pad - 1), str(text), font=font, fill=(int(color[0]), int(color[1]), int(color[2]), 255))
    arr = np.array(patch)
    _patch_cache[key] = arr
    if len(_patch_cache) > 2000:
        _patch_cache.clear()
    return arr


def paste(img, patch, x, y):
    h, w = img.shape[:2]
    ph, pw = patch.shape[:2]
    x0, y0 = int(x), int(y)
    x1, y1 = min(w, x0 + pw), min(h, y0 + ph)
    if x0 >= x1 or y0 >= y1:
        return
    src = patch[y0 - y:y1 - y, x0 - x:x1 - x]
    alpha = src[:, :, 3:4].astype(np.float32) / 255.0
    rgb = src[:, :, :3].astype(np.float32)
    region = img[y0:y1, x0:x1].astype(np.float32)
    region[:] = region * (1 - alpha) + rgb[:, :, ::-1] * alpha  # 注意 BGR


def draw_text(img, text, org, color=(255, 255, 255), size_px=16, bg=None):
    """在 BGR 图像上绘制中文文本，org 为左上角。返回 (w, h)。"""
    if text is None or str(text) == "":
        return 0, 0
    patch = _render(text, size_px, color, bg)
    if patch is None:
        import cv2
        cv2.putText(img, str(text), (int(org[0]), int(org[1]) + size_px),
                    cv2.FONT_HERSHEY_SIMPLEX, size_px / 24.0, color, 1, cv2.LINE_AA)
        return 0, 0
    paste(img, patch, org[0], org[1])
    return patch.shape[1], patch.shape[0]


def draw_text_bg(img, text, org, color, bg_color, scale=1.0):
    """彩色底 + 白字标签，类似原 draw_label。org 为标签左上角。"""
    size_px = max(12, int(14 * scale))
    patch = _render(text, size_px, color, bg_color)
    if patch is None:
        import cv2
        cv2.putText(img, str(text), (int(org[0]), int(org[1]) + size_px),
                    cv2.FONT_HERSHEY_SIMPLEX, size_px / 24.0, color, 1, cv2.LINE_AA)
        return 0, 0
    paste(img, patch, org[0], org[1])
    return patch.shape[1], patch.shape[0]


def draw_panel(img, lines, org=(12, 12), scale=1.0, bg=(20, 20, 20), alpha=0.65):
    """半透明信息面板，lines 为 [(文本, 颜色), ...] 或纯字符串列表。返回 (w, h)。"""
    items = [(l, (255, 255, 255)) if isinstance(l, str) else l for l in lines]
    size_px = max(14, int(16 * scale))
    lh = size_px + 10 * int(scale)
    max_w = 0
    for t, _ in items:
        tw, _ = text_wh(t, size_px)
        max_w = max(max_w, tw)
    pad = int(12 * scale)
    w = max_w + pad * 2
    h = lh * len(items) + pad
    x, y = int(org[0]), int(org[1])

    ih, iw = img.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(iw, x + w), min(ih, y + h)
    if x0 < x1 and y0 < y1:
        import cv2
        overlay = img.copy()
        cv2.rectangle(overlay, (x0, y0), (x1, y1), bg, -1)
        cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)

    for i, (t, c) in enumerate(items):
        ty = y + pad + lh * i
        draw_text(img, t, (x + pad, ty), c, size_px)
    return w, h
