"""Video frame extraction utilities."""
from pathlib import Path
from PIL import Image

SUPPORTED_FORMATS = {".mp4", ".avi", ".mov", ".mkv"}


def extract_frames(video_path: str, fps: int = 1):
    try: import cv2
    except ImportError: raise ImportError("OpenCV needed. Run: pip install opencv-python")
    path = Path(video_path)
    if not path.exists(): raise FileNotFoundError(f"Video not found: {path}")
    if path.suffix.lower() not in SUPPORTED_FORMATS: raise ValueError(f"Unsupported format: {path.suffix}")
    cap = cv2.VideoCapture(str(path))
    video_fps = cap.get(cv2.CAP_PROP_FPS)
    frame_interval = max(1, int(video_fps / fps))
    frames = []
    frame_count = 0
    while True:
        ret, frame = cap.read()
        if not ret: break
        if frame_count % frame_interval == 0:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            seconds = frame_count / video_fps
            h = int(seconds // 3600); m = int((seconds % 3600) // 60); s = int(seconds % 60)
            timestamp = f"{h:02d}:{m:02d}:{s:02d}"
            frames.append((pil_img, timestamp))
        frame_count += 1
    cap.release()
    if not frames: raise ValueError(f"No frames extracted from: {path}")
    return frames
