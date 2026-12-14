"""
VideoRAG — Image and Video RAG
See. Search. Retrieve. Understand.

Usage:
    from videorag import VideoRAG
    
    rag = VideoRAG()
    rag.index("./photos/")
    results = rag.query("find person")
    rag.show(results)

说明（觅影 web 应用）：
    * web 应用仅使用 core.py / indexer.py / retriever.py / store/ / detectors/ /
      backends/ / ocr.py / multimodal.py。
    * api.py（独立 REST 服务）、cli.py（命令行）、visualizer.py（rag.show）、
      utils/camera.py（摄像头采集）是 VideoRAG 库自带的独立功能，
      觅影 web 应用未使用，保留以维持库完整性。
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
