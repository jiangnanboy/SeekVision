"""觅影 — 搜索路由"""
import os
import base64
import tempfile
from io import BytesIO
from PIL import Image, ImageDraw

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from pydantic import BaseModel

from models import get_db, User, Project, SearchHistory
from auth import get_current_user
from routes.index_routes import _get_rag

router = APIRouter(prefix="/api/projects/{project_id}/search", tags=["Search"])


def _image_to_base64(image: Image.Image) -> str:
    buf = BytesIO()
    image.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()


def _annotate_image(image_path: str, bbox: list, label: str = "", score: float = 0.0) -> str:
    """Draw bounding box on image and return base64."""
    if not os.path.exists(image_path):
        return ""

    img = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(img)

    if bbox and len(bbox) == 4:
        x1, y1, x2, y2 = [int(v) for v in bbox]
        w, h = img.size
        if not (x1 == 0 and y1 == 0 and x2 == w and y2 == h):
            # Box
            draw.rectangle([x1-1, y1-1, x2+1, y2+1], outline=(0, 0, 0), width=4)
            draw.rectangle([x1, y1, x2, y2], outline=(0, 255, 0), width=3)

            # Label
            text = f" {label} {score:.2f} "
            try:
                tb = draw.textbbox((0, 0), text)
                tw = tb[2] - tb[0]
                th = tb[3] - tb[1]
            except:
                tw, th = len(text) * 8, 14

            ly = y1 - th - 6
            if ly < 0:
                ly = y1 + 4
            draw.rectangle([x1, ly, x1 + tw + 8, ly + th + 6], fill=(0, 0, 0))
            draw.text((x1 + 4, ly + 2), text, fill=(0, 255, 0))

    return _image_to_base64(img)


@router.post("/text")
def search_text(
    project_id: int,
    text: str = Form(...),
    top_k: int = Form(10),
    understand: bool = Form(False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    rag = _get_rag(project_id, db)

    if rag.count() == 0:
        return {"query": text, "results": [], "count": 0, "message": "Nothing indexed yet"}

    try:
        results = rag.query(text=text, top_k=top_k, understand=understand)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {e}")

    # Annotate results
    enriched = []
    for r in results:
        img_path = r.get("image_path", "")
        b64 = _annotate_image(
            img_path,
            r.get("bbox", []),
            r.get("label", ""),
            r.get("score", 0)
        )
        enriched.append({
            **r,
            "annotated_image": f"data:image/jpeg;base64,{b64}" if b64 else "",
            "filename": os.path.basename(img_path)
        })

    # Save search history
    history = SearchHistory(
        project_id=project_id,
        query_text=text,
        query_type="text",
        top_k=top_k,
        result_count=len(results)
    )
    db.add(history)
    db.commit()

    return {"query": text, "results": enriched, "count": len(enriched)}


@router.post("/reference")
async def search_reference(
    project_id: int,
    top_k: int = Form(10),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    rag = _get_rag(project_id, db)

    if rag.count() == 0:
        return {"results": [], "count": 0, "message": "Nothing indexed yet"}

    # Save temp reference image
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f"_{file.filename}")
    try:
        content = await file.read()
        tmp.write(content)
        tmp.close()

        results = rag.query(reference=tmp.name, top_k=top_k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {e}")
    finally:
        if os.path.exists(tmp.name):
            os.unlink(tmp.name)

    enriched = []
    for r in results:
        img_path = r.get("image_path", "")
        b64 = _annotate_image(
            img_path,
            r.get("bbox", []),
            r.get("label", ""),
            r.get("score", 0)
        )
        enriched.append({
            **r,
            "annotated_image": f"data:image/jpeg;base64,{b64}" if b64 else "",
            "filename": os.path.basename(img_path)
        })

    history = SearchHistory(
        project_id=project_id,
        query_text=f"[reference: {file.filename}]",
        query_type="reference",
        top_k=top_k,
        result_count=len(results)
    )
    db.add(history)
    db.commit()

    return {"reference": file.filename, "results": enriched, "count": len(enriched)}


@router.get("/history")
def search_history(
    project_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    project = db.query(Project).filter(
        Project.id == project_id, Project.owner_id == user.id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    history = db.query(SearchHistory).filter(
        SearchHistory.project_id == project_id
    ).order_by(SearchHistory.created_at.desc()).limit(20).all()

    return [
        {
            "id": h.id, "query_text": h.query_text,
            "query_type": h.query_type, "top_k": h.top_k,
            "result_count": h.result_count, "created_at": str(h.created_at)
        }
        for h in history
    ]
