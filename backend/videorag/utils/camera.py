"""Live camera frame capture utilities."""
from PIL import Image


def capture_frames(camera_id=0, fps=1, buffer_seconds=60):
    try: import cv2
    except ImportError: raise ImportError("OpenCV needed. Run: pip install opencv-python")
    import time
    cap = cv2.VideoCapture(camera_id)
    if not cap.isOpened(): raise RuntimeError(f"Cannot open camera {camera_id}.")
    print(f"[VideoRAG] Camera {camera_id} opened. Capturing at {fps} FPS...")
    interval = 1.0 / fps
    last_capture = 0
    try:
        while True:
            ret, frame = cap.read()
            if not ret: continue
            now = time.time()
            if now - last_capture >= interval:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                pil_img = Image.fromarray(rgb)
                timestamp = time.strftime("%H:%M:%S")
                last_capture = now
                yield pil_img, timestamp
    finally:
        cap.release()
        print("[VideoRAG] Camera released.")


def capture_single(camera_id=0):
    try: import cv2
    except ImportError: raise ImportError("Run: pip install opencv-python")
    cap = cv2.VideoCapture(camera_id)
    if not cap.isOpened(): raise RuntimeError(f"Cannot open camera {camera_id}.")
    ret, frame = cap.read(); cap.release()
    if not ret: raise RuntimeError("Failed to capture frame.")
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return Image.fromarray(rgb)
