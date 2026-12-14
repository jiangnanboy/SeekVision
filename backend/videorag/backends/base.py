"""Backend base interface."""

import numpy as np
from PIL import Image


class BackendBase:
    name = "base"
    embed_dim = 512

    def embed_image(self, image: Image.Image) -> np.ndarray:
        raise NotImplementedError

    def embed_text(self, text: str, domain_hint: str = None) -> np.ndarray:
        raise NotImplementedError

    def warmup(self):
        dummy = Image.new("RGB", (224, 224))
        self.embed_image(dummy)
