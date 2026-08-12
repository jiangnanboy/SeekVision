"""Embedder base interface."""

import numpy as np
from PIL import Image


class EmbedderBase:
    embed_dim = 512
    
    def embed_image(self, image: Image.Image) -> np.ndarray:
        raise NotImplementedError("Implement embed_image()")
    
    def embed_text(self, text: str, domain_hint: str = None) -> np.ndarray:
        raise NotImplementedError("Implement embed_text()")
