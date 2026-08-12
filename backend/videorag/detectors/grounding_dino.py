"""Grounding DINO detector — open-vocabulary detection."""

import os, numpy as np
from PIL import Image
from pathlib import Path
from .base import DetectorBase

MODEL_DIR = os.path.join(Path.home(), ".videorag", "models")


class GroundingDINODetector(DetectorBase):
    
    def __init__(self, text_prompt=None, box_threshold=0.25, text_threshold=0.25):
        self.text_prompt = text_prompt
        self.box_threshold = box_threshold
        self.text_threshold = text_threshold
        self._model = None
        self._processor = None
        self._load()
    
    def _load(self):
        from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
        import torch
        model_id = "IDEA-Research/grounding-dino-tiny"
        self._processor = AutoProcessor.from_pretrained(model_id)
        self._model = AutoModelForZeroShotObjectDetection.from_pretrained(model_id)
        self._model.eval()
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._model = self._model.to(self._device)
    
    def detect(self, image, confidence=0.25, text_prompt=None):
        import torch
        if image.mode != "RGB": image = image.convert("RGB")
        prompt = text_prompt or self.text_prompt or "person. car. object. furniture. bottle."
        if not prompt.endswith("."): prompt += "."
        inputs = self._processor(images=image, text=prompt, return_tensors="pt").to(self._device)
        with torch.no_grad(): outputs = self._model(**inputs)
        w, h = image.size
        try:
            results = self._processor.post_process_grounded_object_detection(
                outputs, inputs.input_ids, threshold=confidence,
                text_threshold=self.text_threshold, target_sizes=[(h,w)]
            )[0]
        except TypeError:
            try:
                results = self._processor.post_process_grounded_object_detection(
                    outputs, inputs.input_ids, box_threshold=confidence,
                    text_threshold=self.text_threshold, target_sizes=[(h,w)]
                )[0]
            except TypeError:
                results = self._manual_post_process(outputs, image, confidence)
        regions = []
        boxes = results["boxes"].cpu().numpy() if hasattr(results["boxes"],'cpu') else np.array(results["boxes"])
        scores = results["scores"].cpu().numpy() if hasattr(results["scores"],'cpu') else np.array(results["scores"])
        labels = results.get("labels", results.get("text",[""]*len(scores)))
        for box, score, label in zip(boxes, scores, labels):
            x1,y1,x2,y2 = map(int, box)
            x1,y1 = max(0,x1),max(0,y1); x2,y2 = min(w,x2),min(h,y2)
            if (x2-x1)<10 or (y2-y1)<10: continue
            regions.append({"crop":image.crop((x1,y1,x2,y2)),"bbox":[x1,y1,x2,y2],
                           "label":str(label).strip(),"confidence":float(score)})
        regions.append({"crop":image,"bbox":[0,0,w,h],"label":"whole_image","confidence":0.1})
        return regions
    
    def _manual_post_process(self, outputs, image, threshold):
        import torch
        logits = outputs.logits.sigmoid()
        boxes = outputs.pred_boxes
        mask = logits.max(dim=-1).values[0] > threshold
        filtered_boxes = boxes[0][mask]
        filtered_scores = logits.max(dim=-1).values[0][mask]
        w, h = image.size
        result_boxes = []
        for box in filtered_boxes:
            cx,cy,bw,bh = box.tolist()
            result_boxes.append([int((cx-bw/2)*w),int((cy-bh/2)*h),int((cx+bw/2)*w),int((cy+bh/2)*h)])
        return {"boxes":torch.tensor(result_boxes) if result_boxes else torch.zeros((0,4)),
                "scores":filtered_scores,"labels":["object"]*len(result_boxes)}
