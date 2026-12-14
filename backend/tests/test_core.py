"""核心逻辑单元测试（无需加载模型，可用 python -m unittest 直接运行）。"""
import os
import sys
import hashlib
import shutil
import tempfile
import unittest

import numpy as np

# 确保能 import backend 包（security / videorag / routes）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from security import hash_password, verify_password  # noqa: E402
from videorag.store.sqlite_store import SQLiteStore  # noqa: E402
from videorag.retriever import Retriever  # noqa: E402
from routes.search import _ts_to_seconds  # noqa: E402


class TestSecurity(unittest.TestCase):
    def test_hash_and_verify(self):
        h = hash_password("secret")
        self.assertIn("$", h)
        self.assertTrue(verify_password("secret", h))
        self.assertFalse(verify_password("wrong", h))

    def test_legacy_sha256_compat(self):
        legacy = hashlib.sha256("admin123".encode()).hexdigest()
        self.assertTrue(verify_password("admin123", legacy))
        self.assertFalse(verify_password("other", legacy))

    def test_empty_stored(self):
        self.assertFalse(verify_password("x", ""))


class TestSQLiteStore(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.store = SQLiteStore(self.dir)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_add_search(self):
        e1 = np.ones(8, dtype=np.float32)
        e2 = np.zeros(8, dtype=np.float32)
        e2[0] = 1.0
        self.store.add("a", e1, {"image_path": "/x/a.jpg", "bbox": [1, 2, 3, 4],
                                 "label": "car", "confidence": 0.9, "source_type": "image",
                                 "ocr_text": "hello"})
        self.store.add("b", e2, {"image_path": "/x/b.jpg", "bbox": [], "label": "whole_image",
                                 "confidence": 0.1, "source_type": "image", "ocr_text": ""})
        self.assertEqual(self.store.count(), 2)

        res = self.store.search(e1, top_k=2)
        self.assertEqual(res[0]["image_path"], "/x/a.jpg")
        self.assertEqual(res[0]["ocr_text"], "hello")

    def test_delete_by_path_and_clear(self):
        e = np.ones(8, dtype=np.float32)
        self.store.add("a", e, {"image_path": "/x/a.jpg"})
        self.store.add("b", e, {"image_path": "/x/b.jpg"})
        self.store.delete_by_path("/x/a.jpg")
        self.assertEqual(self.store.count(), 1)
        self.store.clear()
        self.assertEqual(self.store.count(), 0)

    def test_cache_consistency_after_delete(self):
        e = np.ones(8, dtype=np.float32)
        self.store.add("a", e, {"image_path": "/x/a.jpg"})
        self.store.search(e)  # 预热缓存
        self.store.delete_by_path("/x/a.jpg")
        self.assertEqual(self.store.search(e), [])


class TestRetrieverDedup(unittest.TestCase):
    def test_video_frame_dedup(self):
        r = Retriever(None, None, None)
        results = [
            {"image_path": "/v.mp4", "score": 0.9, "label": "person", "confidence": 0.9,
             "bbox": [1, 2, 3, 4], "timestamp": "00:00:01", "source_type": "video", "ocr_text": ""},
            {"image_path": "/v.mp4", "score": 0.85, "label": "person", "confidence": 0.8,
             "bbox": [5, 6, 7, 8], "timestamp": "00:00:01", "source_type": "video", "ocr_text": ""},
            {"image_path": "/v.mp4", "score": 0.8, "label": "person", "confidence": 0.7,
             "bbox": [9, 9, 9, 9], "timestamp": "00:00:02", "source_type": "video", "ocr_text": ""},
        ]
        out = r._filter_and_format(results, top_k=5)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0]["timestamp"], "00:00:01")
        self.assertEqual(out[1]["timestamp"], "00:00:02")


class TestTsToSeconds(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(_ts_to_seconds("00:01:30"), 90.0)
        self.assertEqual(_ts_to_seconds("1:30"), 90.0)
        self.assertEqual(_ts_to_seconds("90"), 90.0)
        self.assertEqual(_ts_to_seconds(None), 0.0)
        self.assertEqual(_ts_to_seconds(""), 0.0)
        self.assertEqual(_ts_to_seconds("bad"), 0.0)


if __name__ == "__main__":
    unittest.main()
