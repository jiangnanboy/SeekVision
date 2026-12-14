"""SQLite vector store — default. Zero extra dependencies.

向量以 pickle blob 存于 SQLite，同时维护一份内存镜像（id -> ndarray），
搜索时优先读内存、只查元数据列，避免每次搜索反序列化全部 embedding blob。
"""

import sqlite3, pickle, json, threading
import numpy as np
from pathlib import Path
from .base import VectorStoreBase


class SQLiteStore(VectorStoreBase):
    def __init__(self, path: str = "./videorag_index"):
        Path(path).mkdir(parents=True, exist_ok=True)
        self.db_path = f"{path}/videorag.db"
        # check_same_thread=False 允许跨线程使用同一连接，但 sqlite3 连接本身非线程安全，
        # 因此用锁串行化所有访问，避免并发索引/搜索时出现 database is locked 或损坏。
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._lock = threading.Lock()
        self._vec_cache = {}       # id -> np.ndarray（float32 向量内存镜像）
        self._cache_dirty = False  # True 时表示需在下次 search 前从 DB 重建缓存
        self._setup()

    def _setup(self):
        self.conn.execute("""CREATE TABLE IF NOT EXISTS vectors (
            id TEXT PRIMARY KEY, embedding BLOB NOT NULL, image_path TEXT, bbox TEXT,
            timestamp TEXT, confidence REAL, label TEXT, source_type TEXT,
            ocr_text TEXT DEFAULT '', metadata TEXT)""")
        try:
            cols = [row[1] for row in self.conn.execute("PRAGMA table_info(vectors)").fetchall()]
            if "ocr_text" not in cols:
                self.conn.execute("ALTER TABLE vectors ADD COLUMN ocr_text TEXT DEFAULT ''")
                self.conn.commit()
        except: pass
        self.conn.commit()

    def _ensure_cache(self):
        """从 DB 重建向量内存镜像（须在持有 _lock 时调用）。"""
        rows = self.conn.execute("SELECT id, embedding FROM vectors").fetchall()
        cache = {}
        for rid, remb in rows:
            try:
                cache[str(rid)] = np.array(pickle.loads(remb), dtype=np.float32).flatten()
            except Exception:
                continue
        self._vec_cache = cache
        self._cache_dirty = False

    def add(self, id, embedding, metadata={}):
        emb = np.array(embedding, dtype=np.float32).flatten()
        with self._lock:
            self.conn.execute("INSERT OR REPLACE INTO vectors VALUES (?,?,?,?,?,?,?,?,?,?)", (
                str(id), pickle.dumps(emb), str(metadata.get("image_path","")),
                json.dumps(metadata.get("bbox",[])), str(metadata.get("timestamp","")),
                float(metadata.get("confidence",0)), str(metadata.get("label","")),
                str(metadata.get("source_type","image")), str(metadata.get("ocr_text","")),
                json.dumps(metadata)))
            self.conn.commit()
            self._vec_cache[str(id)] = emb

    def search(self, query_vector, top_k=5):
        q = np.array(query_vector, dtype=np.float32).flatten()
        q_dim = len(q)

        with self._lock:
            if self._cache_dirty or not self._vec_cache:
                self._ensure_cache()
            # 只查元数据列（不含 embedding blob），向量从内存镜像取
            rows = self.conn.execute(
                "SELECT id,image_path,bbox,timestamp,confidence,label,source_type,ocr_text,metadata FROM vectors"
            ).fetchall()

        if not rows:
            return []

        valid = []
        for row in rows:
            vec = self._vec_cache.get(str(row[0]))
            if vec is None:
                continue
            if len(vec) == q_dim:
                valid.append((vec, row))

        if not valid:
            dims = set(len(v) for v in self._vec_cache.values()) if self._vec_cache else set()
            print(f"[VideoRAG] Dimension mismatch. Query: {q_dim}, Stored: {dims}")
            return []

        vectors = np.array([v[0] for v in valid], dtype=np.float32)
        q_n = q / (np.linalg.norm(q) + 1e-8)
        v_n = vectors / (np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-8)
        scores = v_n @ q_n
        top_idx = np.argsort(scores)[::-1][:top_k]
        results = []
        for i in top_idx:
            row = valid[i][1]
            try: bbox = json.loads(row[2])
            except: bbox = []
            results.append({"score":round(float(scores[i]),4),"image_path":row[1],"bbox":bbox,
                "timestamp":row[3],"confidence":round(float(row[4]),4),"label":row[5],
                "source_type":row[6],"ocr_text":row[7] if len(row)>7 else ""})
        return results

    def count(self):
        with self._lock:
            return self.conn.execute("SELECT COUNT(*) FROM vectors").fetchone()[0]

    def delete(self, id):
        with self._lock:
            self.conn.execute("DELETE FROM vectors WHERE id=?",(str(id),))
            self.conn.commit()
            self._cache_dirty = True

    def delete_by_path(self, image_path):
        with self._lock:
            self.conn.execute("DELETE FROM vectors WHERE image_path=?", (str(image_path),))
            self.conn.commit()
            self._cache_dirty = True

    def clear(self):
        with self._lock:
            self.conn.execute("DELETE FROM vectors")
            self.conn.commit()
            self._vec_cache = {}
            self._cache_dirty = False
