"""觅影 — 智能分析引擎（OpenCV 5 + YOLO26 用例）。

本包保持轻量：`__init__.py` 不在导入期加载 OpenCV 5，
`service.py` 会在实际运行分析任务时才校验依赖与模型。
"""
