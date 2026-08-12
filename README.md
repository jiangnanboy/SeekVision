# SeekVision 觅影 — 图像视频可视化检索系统

SeekVision觅影系统是图像视频可视化检索系统，支持项目管理、文件上传、索引管理和视觉搜索。

> 你手机里存了几千张照片，要找一张"去年在海边拍的日落"——只能一张张翻。

> 你公司有几百小时的监控录像，要找"那个穿红衣服的人出现在哪个门口"——只能快进着看。

> 你每天拍货架照片，想知道"哪些货架空了需要补货"——只能瞪大眼睛一张张对。

> 安防监控，需要知道小区某个时刻东西丢了。

> **这些问题，觅影帮你解决。**

---

## 觅影是什么？

一句话：**用自然语言搜索你的图片和视频。**

不需要整理，不需要打标签，不需要记文件名。把图片视频丢进去，然后用大白话搜就行。

```
"找那个红色的杯子"
"找有人站在门口的画面"
"找空货架"
```

就像你用搜索引擎搜文字一样——只不过这次搜的是图片和视频的**内容**。

> 觅你所见，搜你所想

<img src="seekvision1.png" alt="Image" width="80%" />

<img src="seekvision2 .png" alt="Image" width="80%" />

<img src="seekvision3.png" alt="Image" width="80%" />

## 快速启动

### 环境要求

- Python 3.9+
- Node.js 18+
- Windows / macOS / Linux

### 1. 安装依赖

```bash
# 后端（VideoRAG 已内置在 backend/videorag/，无需额外安装）
cd backend
pip install -r requirements.txt

# 可选：OCR
pip install easyocr         # 或 paddleocr

# 前端
cd ../frontend
npm install
```

### 2. 启动后端

```bash
cd backend
python main.py
```

启动成功标志：
```
[Init] Default user created: admin / admin123
[VideoRAG] Initializing...
[VideoRAG] Backend: pytorch
[VideoRAG] Detector: default (YOLO)
[VideoRAG] Embedder: default (CLIP)
[VideoRAG] Ready.
INFO:     Uvicorn running on http://0.0.0.0:8000
```

- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health

### 3. 启动前端

```bash
cd frontend
npm run dev
```

- 界面地址：http://localhost:3000
- 默认账号：**admin / admin123**

---

## 功能清单

| 模块 | 功能 | 状态 |
|------|------|------|
| **用户系统** | 注册 / 登录（JWT 认证，24h 有效期） | ✅ |
| | 默认管理员账号自动创建 | ✅ |
| | 路由守卫（未登录跳转登录页） | ✅ |
| **项目管理** | 创建/删除项目，每个项目独立配置 | ✅ |
| | 存储引擎选择（SQLite/ChromaDB/Qdrant） | ✅ |
| | OCR 开关（EasyOCR/PaddleOCR） | ✅ |
| | 多模态模型选择（Qwen2-VL/GPT-4o） | ✅ |
| **文件管理** | 拖拽上传 + 点击选择 | ✅ |
| | 支持 JPG/PNG/WebP/BMP/MP4/AVI/MOV/MKV | ✅ |
| | 文件大小限制 500MB | ✅ |
| | 文件列表 + 删除 | ✅ |
| **索引管理** | 一键索引所有未处理文件 | ✅ |
| | 实时状态（文件数/索引数/检测区域/后端） | ✅ |
| | 清空索引 + 重置文件状态 | ✅ |
| | 索引指定服务器目录 | ✅ |
| **文本搜索** | 自然语言查询 | ✅ |
| | 可选 AI 理解增强（调多模态 LLM） | ✅ |
| | TopK 可调（5/10/20） | ✅ |
| | 搜索历史记录 | ✅ |
| **图片搜索** | 上传参考图以图搜图 | ✅ |
| **结果展示** | 自动绘制边界框标注 | ✅ |
| | Base64 返回标注图片 | ✅ |
| | 显示相似度百分比、标签、OCR 文字 | ✅ |

---

## API 端点全表

| 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|
| `POST` | `/api/auth/register` | ❌ | 注册新用户 |
| `POST` | `/api/auth/login` | ❌ | 登录获取 Token |
| `GET` | `/api/auth/me` | ✅ | 获取当前用户信息 |
| `GET` | `/api/projects/` | ✅ | 项目列表 |
| `POST` | `/api/projects/` | ✅ | 创建项目 |
| `GET` | `/api/projects/{id}` | ✅ | 项目详情 |
| `DELETE` | `/api/projects/{id}` | ✅ | 删除项目（含文件+索引） |
| `POST` | `/api/projects/{id}/files/upload` | ✅ | 上传文件（multipart） |
| `GET` | `/api/projects/{id}/files/` | ✅ | 文件列表 |
| `DELETE` | `/api/projects/{id}/files/{fid}` | ✅ | 删除单个文件 |
| `POST` | `/api/projects/{id}/index/run` | ✅ | 执行增量索引 |
| `GET` | `/api/projects/{id}/index/status` | ✅ | 索引状态 |
| `DELETE` | `/api/projects/{id}/index/clear` | ✅ | 清空索引 |
| `POST` | `/api/projects/{id}/index/folder` | ✅ | 索引指定目录 |
| `POST` | `/api/projects/{id}/search/text` | ✅ | 文本搜索 |
| `POST` | `/api/projects/{id}/search/reference` | ✅ | 图片参考搜索 |
| `GET` | `/api/projects/{id}/search/history` | ✅ | 搜索历史 |
| `GET` | `/api/health` | ❌ | 健康检查 |

---

## license

apache v2.0

