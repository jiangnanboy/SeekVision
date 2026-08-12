"""觅影 — FastAPI 主入口"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from models import init_db
from routes.auth import router as auth_router
from routes.projects import router as projects_router
from routes.files import router as files_router
from routes.index_routes import router as index_router
from routes.search import router as search_router
from config import UPLOAD_DIR

# Init
init_db()

app = FastAPI(
    title="觅影 — 可视化检索系统",
    description="觅你所见，搜你所想",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Uploads static files
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Routes
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(files_router)
app.include_router(index_router)
app.include_router(search_router)


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "觅影", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
