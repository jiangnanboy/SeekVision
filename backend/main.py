"""觅影 — FastAPI 主入口"""
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from models import init_db
from routes.auth import router as auth_router
from routes.projects import router as projects_router
from routes.files import router as files_router
from routes.index_routes import router as index_router
from routes.search import router as search_router
from routes.analytics import router as analytics_router
from routes.monitor import router as monitor_router
from routes.media import router as media_router
from routes.agent import router as agent_router
from config import CORS_ORIGINS

# Init
init_db()

app = FastAPI(
    title="觅影 — 可视化检索系统",
    description="觅你所见，搜你所想",
    version="1.0.0"
)

# CORS（凭据模式下不允许 *，改为显式来源列表）
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(files_router)
app.include_router(index_router)
app.include_router(search_router)
app.include_router(analytics_router)
app.include_router(monitor_router)
app.include_router(media_router)
app.include_router(agent_router)


@app.get("/api/health")
def health():
    info = {"status": "ok", "app": "觅影", "version": "1.0.0"}
    # 分析引擎：OpenCV 5 + YOLO26 模型
    try:
        import cv2
        from analytics import service
        models = service.list_models()
        info["analytics"] = {
            "ready": bool(models) and hasattr(cv2.dnn, "ENGINE_NEW"),
            "opencv5": hasattr(cv2.dnn, "ENGINE_NEW"),
            "models": [os.path.basename(p) for _, p in models],
        }
    except Exception as e:  # noqa: BLE001
        info["analytics"] = {"ready": False, "error": str(e)}
    # 检索后端：torch + CLIP
    try:
        import torch
        import transformers
        info["retrieval"] = {"ready": True, "torch": torch.__version__, "transformers": transformers.__version__}
    except Exception as e:  # noqa: BLE001
        info["retrieval"] = {"ready": False, "error": str(e)}
    return info


if __name__ == "__main__":
    import uvicorn
    # reload=False：分析任务/监控会话等内存状态需要稳定，热重载会导致状态丢失
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=False)
