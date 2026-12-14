"""觅影 — 智能助手路由（L1 单智能体 + 工具调用）。"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project, ProjectFile
from auth import get_current_user
from agents import l1

router = APIRouter(prefix="/api/projects/{project_id}/agent", tags=["Agent"])


class AgentChatRequest(BaseModel):
    message: str
    # 前端界面配置的 LLM 连接信息（可选，存于浏览器 localStorage）；未传则回退环境变量
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""


class AgentContext:
    """工具执行上下文：携带 project_id、db session 与 LLM 配置覆盖。"""

    def __init__(self, project_id: int, db: Session, llm_config: dict = None):
        self.project_id = project_id
        self.db = db
        self.llm_config = llm_config or {}


@router.post("/chat")
def agent_chat(
    project_id: int,
    req: AgentChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    if not req.message or not req.message.strip():
        raise HTTPException(status_code=400, detail="请输入问题")

    files = db.query(ProjectFile).filter(ProjectFile.project_id == project_id).all()
    ctx = AgentContext(project_id, db, {
        "api_key": req.llm_api_key.strip(),
        "base_url": req.llm_base_url.strip(),
        "model": req.llm_model.strip(),
    })

    try:
        result = l1.chat(project, files, req.message.strip(), ctx)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"智能助手执行失败：{e}")

    return result
