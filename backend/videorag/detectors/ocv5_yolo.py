"""OpenCV 5 DNN + YOLO26 检测器适配器。

把 YOLO26 ONNX 检测器（backend/analytics/ocv5_det.py，输入 BGR ndarray，输出 (N,6)）
适配为 VideoRAG 的 DetectorBase 接口（输入 PIL Image，输出 List[Dict]）。

OpenCV 5 与模型均在实例化时才加载，避免影响觅影默认启动流程。
"""

import numpy as np
from PIL import Image

from .base import DetectorBase


class OpenCV5Yolo26Detector(DetectorBase):
    """在检索索引阶段使用 YOLO26（CPU-only OpenCV 5 DNN）作为检测器。"""

    def __init__(self, onnx_path=None, imgsz=640, conf=0.30, classes=None, engine="new"):
        self.onnx_path = onnx_path
        self.imgsz = imgsz
        self.conf = conf
        self.classes = classes
        self.engine = engine
        self._det = None
        self._COCO = None
        self._load()

    def _load(self):
        try:
            import cv2
            if not hasattr(cv2.dnn, "ENGINE_NEW"):
                raise RuntimeError(
                    "需要 OpenCV 5（opencv-python==5.0.0.93）才能使用 YOLO26 检测器"
                )
        except ImportError:
            raise RuntimeError("需要安装 OpenCV 才能使用 YOLO26 检测器")

        from analytics.ocv5_det import Detector, COCO
        from analytics.service import resolve_model_info
        self._COCO = COCO
        model_path, model_size = resolve_model_info(self.imgsz)
        self.imgsz = model_size  # 与 ONNX 固定输入保持一致
        self._det = Detector(
            model_path,
            imgsz=model_size,
            engine=self.engine,
            conf=self.conf,
            classes=self.classes,
        )

    def detect(self, image: Image.Image, confidence: float = 0.25):
        if image.mode != "RGB":
            image = image.convert("RGB")
        # PIL RGB -> OpenCV BGR ndarray（Detector 要求 BGR）
        bgr = np.asarray(image)[:, :, ::-1].copy()

        dets = self._det(bgr, conf=confidence)
        w, h = image.size
        regions = []
        for d in dets:
            x1, y1, x2, y2 = [int(v) for v in d[:4]]
            if (x2 - x1) < 2 or (y2 - y1) < 2:
                continue
            regions.append({
                "crop": image.crop((x1, y1, x2, y2)),
                "bbox": [x1, y1, x2, y2],
                "label": self._COCO[int(d[5])],
                "confidence": float(d[4]),
            })

        # 保持与默认检测器一致：整图作为兜底区域
        regions.append({
            "crop": image,
            "bbox": [0, 0, w, h],
            "label": "whole_image",
            "confidence": 0.1,
        })
        return regions
