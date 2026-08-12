"""Detector base interface."""

from PIL import Image
from typing import List, Dict


class DetectorBase:
    def detect(self, image: Image.Image, confidence: float = 0.25) -> List[Dict]:
        raise NotImplementedError("Implement detect() in your detector")
