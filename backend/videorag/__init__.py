"""
VideoRAG — Image and Video RAG
See. Search. Retrieve. Understand.

Usage:
    from videorag import VideoRAG
    
    rag = VideoRAG()
    rag.index("./photos/")
    results = rag.query("find person")
    rag.show(results)
"""

from .core import VideoRAG

__version__ = "0.4.2"
__author__ = "VideoRAG Team"
__license__ = "Apache-2.0"

from .detectors.base import DetectorBase
from .embedders.base import EmbedderBase
from .store.base import VectorStoreBase


def serve(host="0.0.0.0", port=8000):
    from .api import app
    import uvicorn
    uvicorn.run(app, host=host, port=port)
