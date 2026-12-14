"""觅影 — 数据库模型"""
import os
import json
import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, ForeignKey, Float
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    must_change_password = Column(Integer, default=0)  # 0/1：首次登录强制改密
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    projects = relationship("Project", back_populates="owner", cascade="all, delete-orphan")


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, default="")
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    store_type = Column(String(20), default="sqlite")  # sqlite / chroma / qdrant
    ocr_enabled = Column(Integer, default=0)  # 0 or 1
    multimodal_model = Column(String(50), default="")  # "" / qwen2-vl / gpt-4o
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    owner = relationship("User", back_populates="projects")
    files = relationship("ProjectFile", back_populates="project", cascade="all, delete-orphan")


class ProjectFile(Base):
    __tablename__ = "project_files"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    filepath = Column(String(500), nullable=False)
    file_type = Column(String(10), nullable=False)  # image / video
    file_size = Column(Integer, default=0)
    indexed = Column(Integer, default=0)  # 0 or 1
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    project = relationship("Project", back_populates="files")


class SearchHistory(Base):
    __tablename__ = "search_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    query_text = Column(String(500), default="")
    query_type = Column(String(20), default="text")  # text / reference
    top_k = Column(Integer, default=5)
    result_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


def _migrate_users():
    """为存量数据库补充新增列（create_all 不会修改已有表）。"""
    with engine.begin() as conn:
        cols = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(users)")]
        if "must_change_password" not in cols:
            conn.exec_driver_sql(
                "ALTER TABLE users ADD COLUMN must_change_password INTEGER DEFAULT 0"
            )


def init_db():
    Base.metadata.create_all(bind=engine)
    _migrate_users()
    # Create default admin if no users exist
    from security import hash_password, verify_password
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            admin = User(
                username="admin",
                password_hash=hash_password("admin123"),
                must_change_password=1,
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
            # 自动创建默认项目，登录即可进入功能页
            db.add(Project(
                name="默认项目",
                description="自动创建的项目，可在此上传图片/视频进行检索与分析",
                owner_id=admin.id,
                store_type="sqlite",
                ocr_enabled=0,
                multimodal_model="",
            ))
            db.commit()
            print("[Init] Default user created: admin / admin123")
            print("[Init] 警告：请在首次登录后修改默认管理员密码。")
        else:
            # 存量默认管理员若仍使用 admin123，则强制改密
            admin = db.query(User).filter(User.username == "admin").first()
            if admin and verify_password("admin123", admin.password_hash) and not admin.must_change_password:
                admin.must_change_password = 1
                db.commit()
                print("[Init] 检测到默认管理员密码未修改，已要求首次登录后改密。")
    finally:
        db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
