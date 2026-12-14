# SeekVision 觅影 — 图像视频可视化检索与智能分析系统

SeekVision 觅影是一体化视觉系统，集成四大能力：

- 🔍 **可视化检索**：自然语言 / 以图搜图，找图片和视频内容
- 📊 **智能分析**：交通计数、停车监控、安全区告警（视频 + 单图）
- 📡 **实时监控**：摄像头 / RTSP / 浏览器摄像头实时分析
- 🤖 **智能助手**（可选）：自然语言对话式操作，LLM 自动调用检索/索引/分析工具

检测统一使用 **YOLO26**（OpenCV 5 DNN，纯 CPU），检索嵌入使用 **CLIP**。

> 你手机里存了几千张照片，要找一张"去年在海边拍的日落"——只能一张张翻。

> 你公司有几百小时的监控录像，要找"那个穿红衣服的人出现在哪个门口"——只能快进着看。

> 你每天拍货架照片，想知道"哪些货架空了需要补货"——只能瞪大眼睛一张张对。

> 安防监控，需要知道小区某个时刻东西丢了。

> **这些问题，觅影帮你解决。**

---

## 觅影是什么？

一句话：**用自然语言搜索图片视频，用 AI 分析监控画面。**

**① 检索**——不需要整理、打标签、记文件名，把图片视频丢进去，用大白话搜：

```
"找那个红色的杯子"
"找有人站在门口的画面"
"找空货架"
```

**② 智能分析**——对视频/图片做结构化分析：交通计数（按线/方向/类别）、停车监控（占用/移动）、安全区告警（驻留+快照+事件日志）。

**③ 实时监控**——接摄像头/RTSP/浏览器摄像头，逐帧实时分析并推送标注画面与统计，支持在画面上**直接画计数线/安全区域**。

> 觅你所见，搜你所想

## 快速启动

### 环境要求

- Python 3.9+
- Node.js 18+
- Windows / macOS / Linux

### 1. 安装依赖

```bash
# 后端（VideoRAG 已内置在 backend/videorag/）
cd backend
pip install -r requirements.txt
# 依赖已锁定：numpy<2、transformers<5（避免 NumPy 2.x 破坏历史包 / transformers 5.x 接口不兼容）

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
[VideoRAG] Detector: default (YOLO26)
[VideoRAG] Embedder: default (CLIP)
[VideoRAG] Ready.
INFO:     Uvicorn running on http://0.0.0.0:8001
```

- API 文档：http://localhost:8001/docs
- 健康检查：http://localhost:8001/api/health

> 后端默认端口为 **8001**；如需改端口，同步修改 `backend/main.py` 与 `frontend/vite.config.js` 中的端口。

### 3. 启动前端

```bash
cd frontend
npm run dev
```

- 界面地址：http://localhost:3000
- 默认账号：**admin / admin123**（首次登录会强制修改密码）

> ⚠️ **安全提示**：首次登录后请立即修改默认管理员密码；部署到公网/生产环境前，请务必通过环境变量设置强随机 `SECRET_KEY`（默认值仅用于本地开发）。
>
> 上传文件（`/uploads`）与分析产物（`/analytics`）均经过 JWT 鉴权（前端通过 `?token=` 传递）；索引服务器目录（`/index/folder`）仅允许索引受控目录 `backend/data/imports` 或项目上传目录，防止任意目录读取。

### 4. 智能助手（LLM 可配可不配）

「🤖 智能助手」Tab 提供自然语言对话式操作：

- **不配 LLM key**：走「快速路径」规则路由，直接执行——「找/搜 xxx」「列出文件」「索引状态」「执行索引」「列出监控」等口令，返回结构化中文结果。
- **配了 LLM key**：先走快速路径（省 token、更快），匹配不上再交给 LLM 通过 Function Calling 自动调用工具并生成更详细的中文回答。

```bash
# 支持任意 OpenAI 兼容接口（OpenAI / DeepSeek / 本地 vLLM / Ollama 等）
export LLM_API_KEY="sk-..."            # 或 OPENAI_API_KEY
export LLM_BASE_URL="https://api.deepseek.com/v1"   # 可选，默认 OpenAI
export LLM_MODEL="deepseek-chat"        # 可选，默认 gpt-4o-mini
```

### 5. Docker 部署

```bash
docker compose up -d --build
```

- 前端：http://localhost:3000（Nginx 反代 `/api`、`/uploads`、`/analytics`，含 WebSocket）
- 后端：http://localhost:8001
- 数据卷 `seekvision-data` 持久化 `backend/data/`
- 生产环境务必设置强随机 `SECRET_KEY`（`docker compose` 会自动读取 `.env` 或环境变量）

可用环境变量：`SECRET_KEY`、`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`、`MAX_INDEX_JOBS`（默认 2）、`MAX_ANALYTICS_JOBS`（默认 2）。

---

## 功能清单

| 模块 | 功能 | 状态 |
|------|------|------|
| **用户系统** | 注册 / 登录（JWT 认证，24h 有效期，登录限流） | ✅ |
| | 默认管理员账号自动创建 | ✅ |
| | 首次登录强制改密（默认密码检测） | ✅ |
| | 路由守卫（未登录跳转登录页） | ✅ |
| **项目管理** | 创建/删除项目，每个项目独立配置 | ✅ |
| | 存储引擎选择（SQLite/ChromaDB/Qdrant） | ✅ |
| | OCR 开关（EasyOCR/PaddleOCR） | ✅ |
| | 多模态模型选择（Qwen2-VL/GPT-4o） | ✅ |
| **文件管理** | 拖拽上传 + 点击选择 | ✅ |
| | 支持 JPG/PNG/WebP/BMP/MP4/AVI/MOV/MKV | ✅ |
| | 文件大小限制 500MB | ✅ |
| | 文件列表（分页） + 删除 | ✅ |
| **索引管理** | 一键索引（异步任务 + 实时进度） | ✅ |
| | 实时状态（文件数/索引数/检测区域/后端） | ✅ |
| | 清空索引 + 重置文件状态 | ✅ |
| | 索引受控导入目录（`data/imports`） | ✅ |
| **文本搜索** | 自然语言查询 | ✅ |
| | 可选 AI 理解增强（调多模态 LLM） | ✅ |
| | TopK 可调（5/10/20） | ✅ |
| | 搜索历史记录 | ✅ |
| | 搜索可中途停止 | ✅ |
| **图片搜索** | 上传参考图以图搜图 | ✅ |
| **结果展示** | 自动绘制边界框标注 | ✅ |
| | Base64 返回标注图片 | ✅ |
| | 显示相似度百分比、标签、OCR 文字 | ✅ |
| **智能分析** | 视频交通计数（按线，可多条 / 方向 / 类别） | ✅ |
| | 视频车道计数（画区域，峰值/平均，拥堵检测） | ✅ |
| | 视频停车监控（占用/移动 + 占用曲线，区域可选） | ✅ |
| | 视频安全区告警（驻留 + 快照 + 事件日志，区域支持多边形/椭圆） | ✅ |
| | 单图分区计数 / 停车计数 / 区域人员检测 | ✅ |
| | 画面上直接画计数线/区域/椭圆（可视化绘制） | ✅ |
| | 绘制时可自定义线/区域名称，重新打开可回显 | ✅ |
| | 分析可中途停止 + 实时进度（帧数/进度条） | ✅ |
| | 结果中文化（一句话结论 + 摘要表 + 事件表，JSON 折叠） | ✅ |
| **实时监控** | 摄像头 / RTSP / HTTP 视频流 | ✅ |
| | 浏览器本机摄像头（WebSocket 推流） | ✅ |
| | 交通/车道/停车/安全区四种类型（与智能分析对齐） | ✅ |
| | 多监控会话并排显示 + 实时统计曲线 + 告警事件流 | ✅ |
| | 画面点击放大查看、停止后保留画面、帧间隔调速 | ✅ |
| | 中文标注画面 + 中文告警事件（含驻留时长/区域名） | ✅ |
| **智能助手** | 自然语言对话式操作（LLM 可配可不配，无 key 走快速路径） | ✅ |
| | 工具：检索 / 文件列表 / 索引状态 / 执行索引 / 发起分析 | ✅ |
| | 实时监控：列会话 / 查统计 / 启停监控 | ✅ |
| | 支持任意 OpenAI 兼容接口（OpenAI/DeepSeek/vLLM/Ollama） | ✅ |
| **检测引擎** | YOLO26（OpenCV 5 DNN，纯 CPU） | ✅ |
| **并发控制** | 索引/分析任务并发上限（默认 2，可用环境变量调整） | ✅ |

---

## 功能截图

**⚙️ 索引管理** —— 上传文件 → 一键索引（异步任务 + 实时进度）

<img src="docs/索引功能.png" alt="索引功能" width="80%" />

**🔍 可视化检索** —— 自然语言 / 以图搜图，自动标注结果

<img src="docs/搜索功能.png" alt="搜索功能" width="80%" />

**📊 智能分析** —— 交通计数 / 车道计数 / 停车监控 / 安全区告警（可视化绘制）

<img src="docs/智能分析.png" alt="智能分析" width="80%" />

**📡 实时监控** —— 摄像头 / RTSP 逐帧分析，实时统计与告警

<img src="docs/实时监控.png" alt="实时监控" width="80%" />

**🤖 智能助手** —— 自然语言对话式操作（LLM 可配可不配）

<img src="docs/智能助手.png" alt="智能助手" width="80%" />

---

## API 端点全表

| 方法 | 路径 | 认证 | 说明 |
|------|------|------|------|
| `POST` | `/api/auth/register` | ❌ | 注册新用户 |
| `POST` | `/api/auth/login` | ❌ | 登录获取 Token |
| `GET` | `/api/auth/me` | ✅ | 获取当前用户信息 |
| `POST` | `/api/auth/change-password` | ✅ | 修改密码（清强制改密标记） |
| `GET` | `/api/projects/` | ✅ | 项目列表 |
| `POST` | `/api/projects/` | ✅ | 创建项目 |
| `GET` | `/api/projects/{id}` | ✅ | 项目详情 |
| `DELETE` | `/api/projects/{id}` | ✅ | 删除项目（含文件+索引） |
| `POST` | `/api/projects/{id}/files/upload` | ✅ | 上传文件（multipart） |
| `GET` | `/api/projects/{id}/files/` | ✅ | 文件列表 |
| `DELETE` | `/api/projects/{id}/files/{fid}` | ✅ | 删除单个文件 |
| `POST` | `/api/projects/{id}/index/run` | ✅ | 执行增量索引（异步，返回 job_id） |
| `GET` | `/api/projects/{id}/index/jobs/{job_id}` | ✅ | 索引任务进度 |
| `GET` | `/api/projects/{id}/index/jobs` | ✅ | 索引任务列表 |
| `GET` | `/api/projects/{id}/index/status` | ✅ | 索引状态 |
| `DELETE` | `/api/projects/{id}/index/clear` | ✅ | 清空索引 |
| `POST` | `/api/projects/{id}/index/folder` | ✅ | 索引指定目录 |
| `POST` | `/api/projects/{id}/search/text` | ✅ | 文本搜索 |
| `POST` | `/api/projects/{id}/search/reference` | ✅ | 图片参考搜索 |
| `GET` | `/api/projects/{id}/search/history` | ✅ | 搜索历史 |
| `GET` | `/api/projects/{id}/analytics/models` | ✅ | 分析引擎模型列表 |
| `POST` | `/api/projects/{id}/analytics/traffic` | ✅ | 交通计数分析 |
| `POST` | `/api/projects/{id}/analytics/parking` | ✅ | 停车监控分析 |
| `POST` | `/api/projects/{id}/analytics/zones` | ✅ | 安全区告警分析 |
| `POST` | `/api/projects/{id}/analytics/lanes` | ✅ | 车道计数分析（画区域，峰值/平均） |
| `POST` | `/api/projects/{id}/analytics/image/count` | ✅ | 单图分区计数 |
| `POST` | `/api/projects/{id}/analytics/image/parking` | ✅ | 单图停车计数 |
| `POST` | `/api/projects/{id}/analytics/image/zones` | ✅ | 单图区域人员检测 |
| `GET` | `/api/projects/{id}/analytics/jobs/{job_id}` | ✅ | 分析任务状态/结果 |
| `GET` | `/api/projects/{id}/analytics/jobs` | ✅ | 分析任务列表 |
| `POST` | `/api/projects/{id}/analytics/jobs/{job_id}/cancel` | ✅ | 取消运行中的分析任务 |
| `POST` | `/api/projects/{id}/monitor/start` | ✅ | 启动实时监控会话 |
| `POST` | `/api/projects/{id}/monitor/{sid}/stop` | ✅ | 停止监控会话 |
| `GET` | `/api/projects/{id}/monitor/{sid}/frame` | ✅ | 实时标注帧（JPEG） |
| `GET` | `/api/projects/{id}/monitor/{sid}/stats` | ✅ | 实时统计/事件 |
| `WS` | `/api/projects/{id}/monitor/{sid}/ws` | ✅ | 实时数据通道（标注帧+统计） |
| `GET` | `/api/projects/{id}/monitor` | ✅ | 活动监控会话列表 |
| `POST` | `/api/projects/{id}/agent/chat` | ✅ | 智能助手对话（LLM 工具调用） |
| `GET` | `/uploads/{pid}/{path}` | ✅ | 受保护的媒体文件（支持 `?token=`） |
| `GET` | `/analytics/{pid}/{path}` | ✅ | 受保护的分析产物（支持 `?token=`） |
| `GET` | `/api/health` | ❌ | 健康检查（含模型/依赖状态） |

---

## 技术架构

| 环节 | 模型 | 运行时依赖 |
|------|------|-----------|
| 检测（检索/分析/监控） | **YOLO26**（`yolo26n_640/960.onnx`） | OpenCV 5 DNN + NumPy，**无 torch** |
| 嵌入（检索向量化） | CLIP（`clip-vit-base-patch32`） | torch + transformers |

检测模型在 `backend/analytics/models/`；检测器适配器在 `backend/videorag/detectors/ocv5_yolo.py`；
CLIP 嵌入后端在 `backend/videorag/backends/pytorch_backend.py`。

> 说明：torch 仅用于 CLIP 嵌入（搜索），检测已完全走 OpenCV 5 DNN。
> 分析结果视频由 OpenCV 以 mp4v 编码，浏览器 `<video>` 无法直接播放，后端用 imageio-ffmpeg 自动转码为 H.264。

### 智能体层（L1，可选）

「智能助手」按 `docs/agent-system-design.md` 的 L1 方案实现：单个 LLM 编排器 + Function Calling，
把现有 `videorag` / `analytics` 能力薄封装为 Tool（不重写底层逻辑）。

```
backend/agents/
├── llm.py          # OpenAI 兼容 LLM 客户端（Function Calling）
├── tools.py        # 工具 schema + 执行（检索/文件/索引/分析）
└── l1.py           # 编排器（循环：LLM 决定 → 调工具 → 回填 → 汇总）
backend/routes/agent.py   # POST /api/projects/{id}/agent/chat
```

工具侧严格校验参数归属（`file_id`/`project_id`），LLM 幻觉参数不会越权；检索/分析仍可走原有 REST 直连作为兜底。

> 设计原则：分析（交通计数/车道计数/停车/安全区）与实时监控需要在画面上绘制计数线/区域，坐标无法用文字描述。
> 助手对这类需求**直接引导用户到「智能分析」或「实时监控」页可视化绘制**，不尝试代劳、不编造坐标。

---

## 智能分析（OpenCV 5 + YOLO26）

觅影内置四大视频分析能力，与检索能力互补：

- **交通计数**：按计数线（可多条）统计穿越方向/类别
- **车道计数**：画多个车道区域，统计每个区域车辆数的峰值/平均（拥堵检测）
- **停车监控**：静止/移动 + 占用曲线（停车区域可选，留空统计整个画面）
- **安全区告警**：驻留时长 + 快照 + 事件日志（区域支持多边形/椭圆）

并支持单张图片的分区计数 / 停车计数 / 区域人员检测。分析可中途停止、有实时进度，
结果以中文呈现（一句话结论 + 摘要表 + 事件表）。核心代码已内置在 `backend/analytics/`，无需依赖外部目录。

### 启用（一次性）

```bash
# 1. 安装 OpenCV 5（CPU-only，分析功能依赖新的 DNN 引擎）
pip install opencv-python==5.0.0.93

# 2. 导出 YOLO26 ONNX 模型到 backend/analytics/models/
cd backend
python -m analytics.export_models

# 3. 重启后端，即可在项目详情页「智能分析」tab 使用
python main.py
```

未安装 OpenCV 5 时觅影照常启动，仅分析相关接口返回友好提示；
分析产物（标注视频/CSV/快照/占用图）存放在 `backend/data/analytics/{project_id}/{job_id}/`。

---

## 实时监控（OpenCV 5 + YOLO26）

觅影支持对**摄像头 / RTSP / HTTP 视频流 / 本地视频 / 浏览器本机摄像头**进行实时分析，与检索、离线分析互补：

- **交通计数**：实时按线（可多条）/方向/类别统计通行量
- **车道计数**：实时统计各车道区域内的车辆数
- **停车监控**：实时停车占用 + 移动车辆识别（区域可选）
- **安全区告警**：人员驻留时长 + 实时告警事件（区域支持多边形/椭圆）

前端「📡 实时监控」tab 支持两种方式：
1. **浏览器本机摄像头**（勾选「使用本机摄像头」）：`getUserMedia` 采集 → WebSocket 推流到后端 → 实时返回标注画面与统计
2. **服务端视频源**：摄像头序号(`0`)/RTSP/HTTP/项目内视频，后端逐帧分析并通过 WebSocket 推送结果

数据通道：`WS /api/projects/{id}/monitor/{session_id}/ws`（二进制=标注帧，文本=JSON 统计）。
后端在 `backend/analytics/live.py` 中以后台线程持续逐帧推理（CPU-only）。启动监控会话：

```
POST /api/projects/{id}/monitor/start
{ "kind": "traffic", "source": "rtsp://...", "lines": [{"name":"Road","a":[0.2,0.6],"b":[0.7,0.6]}] }
# 车道计数（画多个车道区域，实时统计各车道车辆数）：
{ "kind": "lanes", "file_id": 1, "zones": [{"name":"左车道","pts":[[0,0.2],[1,0.2],[1,0.5],[0,0.5]]}] }
# 安全区告警（驻留告警；every 为帧间隔可提速，dwell_s 为驻留阈值秒；区域可用椭圆 a/b 外接矩形对角）：
{ "kind": "zone", "file_id": 1, "zones": [{"name":"大门入口","pts":[[0.2,0.4],[0.8,0.4],[0.8,0.9],[0.2,0.9]]}], "every": 2, "dwell_s": 0.5 }
# 浏览器摄像头：
{ "kind": "traffic", "camera": true, "lines": [...] }
```

---

## 单元测试

```bash
cd backend
python -m unittest tests.test_core -v
```

覆盖：密码哈希/校验（含旧版 SHA256 兼容）、SQLite 向量库（增/查/删/清 + 缓存一致性）、
检索结果去重、时间戳解析。测试无需加载模型，秒级完成。

---

## license

本项目代码采用 **Apache 2.0** 许可证。


