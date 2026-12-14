"""觅影 — 配置"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
INDEX_DIR = os.path.join(DATA_DIR, "indexes")
ANALYTICS_DIR = os.path.join(DATA_DIR, "analytics")
ANALYTICS_MODEL_DIR = os.path.join(BASE_DIR, "analytics", "models")
# 受控导入目录：index_folder 仅允许索引该目录（及项目上传目录）下的内容，防止任意目录读取
IMPORT_DIR = os.path.join(DATA_DIR, "imports")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(INDEX_DIR, exist_ok=True)
os.makedirs(ANALYTICS_DIR, exist_ok=True)
os.makedirs(ANALYTICS_MODEL_DIR, exist_ok=True)
os.makedirs(IMPORT_DIR, exist_ok=True)

# JWT
SECRET_KEY = os.getenv("SECRET_KEY") or "videorag-secret-change-in-production"
if SECRET_KEY == "videorag-secret-change-in-production":
    print("[Config] 警告：正在使用默认 SECRET_KEY，生产环境请设置环境变量 SECRET_KEY。")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

# CORS 允许来源（逗号分隔）。与 allow_credentials=True 一起使用时不能使用 *。
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if o.strip()
]

# Database
DATABASE_URL = f"sqlite:///{os.path.join(DATA_DIR, 'videorag_app.db')}"

# Supported file types
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}
MAX_UPLOAD_SIZE = 500 * 1024 * 1024  # 500MB
