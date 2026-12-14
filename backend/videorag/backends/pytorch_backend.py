"""PyTorch backend — 仅负责 CLIP 嵌入（检索用）。

检测已统一改用 YOLO26（OpenCV 5 DNN），见 videorag/detectors/ocv5_yolo.py。
本模块不再加载任何 YOLO 检测模型。
"""

import os
import numpy as np
from PIL import Image
from pathlib import Path
from .base import BackendBase

os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

MODEL_DIR = os.path.join(Path.home(), ".videorag", "models")


class PyTorchBackend(BackendBase):
    name = "pytorch"

    def __init__(self):
        os.makedirs(MODEL_DIR, exist_ok=True)
        import warnings
        warnings.filterwarnings("ignore")
        self._load_clip()

    def _load_clip(self):
        import torch
        from transformers import CLIPModel, CLIPProcessor
        self._clip = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
        self._clip_proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        self._clip.eval()
        self.embed_dim = self._clip.config.projection_dim

    def embed_image(self, image):
        import torch
        try:
            if image.mode != "RGB":
                image = image.convert("RGB")
            inp = self._clip_proc(images=image, return_tensors="pt")
            with torch.no_grad():
                vis = self._clip.vision_model(pixel_values=inp["pixel_values"])
                proj = self._clip.visual_projection(vis.pooler_output)
            e = proj[0].detach().cpu().numpy().astype(np.float32)
            norm = np.linalg.norm(e)
            return e / norm if norm > 0 else e
        except Exception:
            return np.zeros(self.embed_dim, dtype=np.float32)

    def embed_text(self, text, domain_hint=None):
        import torch
        try:
            query = f"{text} {domain_hint}" if domain_hint else text
            inp = self._clip_proc(text=[query], return_tensors="pt", padding=True, truncation=True)
            with torch.no_grad():
                tout = self._clip.text_model(input_ids=inp["input_ids"], attention_mask=inp["attention_mask"])
                proj = self._clip.text_projection(tout.pooler_output)
            e = proj[0].detach().cpu().numpy().astype(np.float32)
            norm = np.linalg.norm(e)
            return e / norm if norm > 0 else e
        except Exception:
            return np.zeros(self.embed_dim, dtype=np.float32)
