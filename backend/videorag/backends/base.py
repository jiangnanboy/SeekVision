"""Backend base interface."""

import numpy as np
from PIL import Image
from typing import List, Dict


class BackendBase:
    name = "base"
    embed_dim = 512
    
    def detect(self, image: Image.Image, confidence: float = 0.25) -> List[Dict]:
        raise NotImplementedError
    
    def embed_image(self, image: Image.Image) -> np.ndarray:
        raise NotImplementedError
    
    def embed_text(self, text: str, domain_hint: str = None) -> np.ndarray:
        raise NotImplementedError
    
    def warmup(self):
        dummy = Image.new("RGB", (224, 224))
        self.detect(dummy)
        self.embed_image(dummy)
