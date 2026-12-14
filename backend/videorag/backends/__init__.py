import threading

from .base import BackendBase
from .pytorch_backend import PyTorchBackend

__all__ = ["BackendBase", "PyTorchBackend", "auto_select_backend"]

# 进程级单例：CLIP 模型较大，多个项目共用一个嵌入后端，避免重复加载。
_backend_instance = None
_backend_lock = threading.Lock()


def auto_select_backend():
    """返回 CLIP 嵌入后端。检测已统一使用 YOLO26（OpenCV 5 DNN），与后端解耦。"""
    global _backend_instance
    if _backend_instance is None:
        with _backend_lock:
            if _backend_instance is None:
                _backend_instance = PyTorchBackend()
    return _backend_instance
