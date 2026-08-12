"""VideoRAG REST API — FastAPI based."""

import os
import json
import shutil
import tempfile
from pathlib import Path

try:
    from fastapi import FastAPI, UploadFile, File, Form, HTTPException
    from fastapi.responses import JSONResponse
    import uvicorn
except ImportError:
    raise ImportError("FastAPI not installed. Run: pip install fastapi uvicorn python-multipart")

from .core import VideoRAG

app = FastAPI(title="VideoRAG API", description="See. Search. Retrieve.", version="0.4.0")
rag = None


def get_rag():
    global rag
    if rag is None:
        store = os.getenv("VIDEORAG_STORE", "sqlite")
        domain = os.getenv("VIDEORAG_DOMAIN", None)
        index_path = os.getenv("VIDEORAG_INDEX", "./videorag_index")
        rag = VideoRAG(store=store, domain_hint=domain, index_path=index_path)
    return rag


@app.get("/")
def root():
    return {"name":"VideoRAG API","version":"0.4.0","tagline":"See. Search. Retrieve.",
            "endpoints":{"POST /index/folder":"Index folder","POST /index/video":"Index video",
                         "POST /index/upload":"Upload & index","POST /query/text":"Text search",
                         "POST /query/reference":"Image search","GET /status":"Index status",
                         "DELETE /index":"Clear index"}}


@app.get("/status")
def status():
    r = get_rag()
    return {"indexed_regions":r.count(),"store":r._store_type,"domain_hint":r.domain_hint}


@app.post("/index/folder")
def index_folder(path: str = Form(...)):
    r = get_rag()
    try:
        r.index(path)
        return {"status":"success","indexed_regions":r.count(),"source":path}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/index/video")
def index_video(path: str = Form(...), fps: int = Form(1)):
    r = get_rag()
    try:
        r.index(path, fps=fps)
        return {"status":"success","indexed_regions":r.count(),"source":path,"fps":fps}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/index/upload")
async def index_upload(files: list[UploadFile] = File(...)):
    r = get_rag()
    upload_dir = tempfile.mkdtemp(prefix="videorag_upload_")
    try:
        for f in files:
            file_path = os.path.join(upload_dir, f.filename)
            with open(file_path, "wb") as out:
                content = await f.read()
                out.write(content)
        r.index(upload_dir)
        return {"status":"success","files_uploaded":len(files),"indexed_regions":r.count()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        shutil.rmtree(upload_dir, ignore_errors=True)


@app.post("/query/text")
def query_text(text: str = Form(...), top_k: int = Form(5)):
    r = get_rag()
    try:
        results = r.query(text=text, top_k=top_k)
        return {"query":text,"results":results,"count":len(results)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/query/reference")
async def query_reference(file: UploadFile = File(...), top_k: int = Form(5)):
    r = get_rag()
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f"_{file.filename}")
    try:
        content = await file.read()
        tmp.write(content)
        tmp.close()
        results = r.query(reference=tmp.name, top_k=top_k)
        return {"reference":file.filename,"results":results,"count":len(results)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        os.unlink(tmp.name)


@app.delete("/index")
def clear_index():
    r = get_rag()
    r.clear()
    return {"status":"cleared","indexed_regions":0}


def serve(host: str = "0.0.0.0", port: int = 8000):
    print(f"[VideoRAG] Starting API server on {host}:{port}")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    serve()
