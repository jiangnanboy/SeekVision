"""VideoRAG Re-ranker — improves result quality on large datasets."""

import numpy as np
from PIL import Image


class ReRanker:
    
    def __init__(self, model_name="openai/clip-vit-base-patch32"):
        self._model = None
        self._proc = None
        self._load(model_name)
    
    def _load(self, model_name):
        try:
            import torch
            from transformers import CLIPModel, CLIPProcessor
            import warnings
            warnings.filterwarnings("ignore")
            self._model = CLIPModel.from_pretrained(model_name)
            self._proc = CLIPProcessor.from_pretrained(model_name)
            self._model.eval()
        except Exception as e:
            print(f"[VideoRAG] Re-ranker init failed: {e}")
    
    def rerank(self, query_text, candidates, top_k=5):
        import torch
        if self._model is None or not candidates:
            return candidates[:top_k]
        scored = []
        for candidate in candidates:
            try:
                path = candidate.get("image_path","")
                if not path or not __import__("os").path.exists(path):
                    scored.append((candidate, candidate.get("score",0))); continue
                image = Image.open(path).convert("RGB")
                bbox = candidate.get("bbox",[])
                if bbox and len(bbox)==4:
                    x1,y1,x2,y2 = bbox
                    if (x2-x1)>10 and (y2-y1)>10: image = image.crop((x1,y1,x2,y2))
                inputs = self._proc(text=[query_text], images=image, return_tensors="pt", padding=True)
                with torch.no_grad():
                    outputs = self._model(**inputs)
                    logit = outputs.logits_per_image[0][0].item()
                # CLIP logits 量级约 ±5，直接 sigmoid 映射到 (0,1)；除以 100 会恒为 0.5 导致重排失效
                score = 1.0 / (1.0 + np.exp(-logit))
                scored.append((candidate, float(score)))
            except:
                scored.append((candidate, candidate.get("score",0)))
        scored.sort(key=lambda x: x[1], reverse=True)
        results = []
        for candidate, new_score in scored[:top_k]:
            candidate["score"] = round(new_score, 4); results.append(candidate)
        return results
