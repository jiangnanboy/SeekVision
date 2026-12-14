"""导出 YOLO26 nano ONNX（640/960）到 backend/analytics/models/。

这是唯一需要 Ultralytics + PyTorch 的一步；导出后分析运行时仅用 OpenCV 5 + NumPy。
用法：
    cd backend
    python -m analytics.export_models
"""

import os
import shutil

from config import ANALYTICS_MODEL_DIR


def main():
    os.makedirs(ANALYTICS_MODEL_DIR, exist_ok=True)
    from ultralytics import YOLO

    for size in (640, 960):
        dst = os.path.join(ANALYTICS_MODEL_DIR, f"yolo26n_{size}.onnx")
        if os.path.exists(dst) and os.path.getsize(dst) > 0:
            print("have", dst)
            continue
        print(f"exporting yolo26n -> {size}x{size} ...")
        path = YOLO("yolo26n.pt").export(
            format="onnx", opset=12, imgsz=size, dynamic=False, nms=False, simplify=True
        )
        shutil.move(path, dst)
        print("wrote", dst)

    print("done. models:", os.listdir(ANALYTICS_MODEL_DIR))


if __name__ == "__main__":
    main()
