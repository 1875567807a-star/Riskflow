# RiskFlow 校园安全智能巡检平台

RiskFlow 是一个面向校园安全场景的多模态隐患感知与整改闭环平台。项目包含 React + Tailwind 前端、FastAPI 后端、SQLite 本地数据库、YOLO/多模态复核能力、实时视频巡检、智慧大屏和整改工单闭环。

## 功能概览

- 图片巡检：上传图片后识别安全隐患并生成风险说明。
- 视频巡检：上传视频或接入摄像头进行抽帧检测。
- 智慧大屏：展示实时视频监控、风险研判、设备态势和整改闭环。
- 设备管控：模拟设备与传感器状态、告警和联动信息。
- 整改管理：将隐患转为工单，支持整改、复核和报告导出。
- AI 复核：可配置豆包视觉模型；未配置时仍可使用本地检测与降级逻辑运行。

## 技术栈

- 前端：React、Vite、Tailwind CSS、ECharts
- 后端：FastAPI、SQLAlchemy、SQLite
- 视觉检测：Ultralytics YOLO / YOLO-World、OpenCV
- 报告导出：ReportLab
- 部署：Docker Compose 或本地脚本

## 目录结构

```text
.
├── backend/                 # FastAPI 后端
│   ├── app/                 # API、数据库模型、服务层
│   ├── models/              # 模型权重，默认保留 yolov8s-worldv2.pt
│   ├── uploads/             # 运行时上传目录，仅保留 .gitkeep
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                # React 前端
│   ├── public/
│   ├── src/
│   ├── package.json
│   ├── package-lock.json
│   └── Dockerfile
├── .env.example             # 根目录环境变量样例
├── docker-compose.yml
├── start-local.ps1          # Windows 一键本地启动
└── start-local.bat
```

## 本地运行

### 方式一：Windows 一键启动

```powershell
.\start-local.ps1
```

脚本会自动创建后端虚拟环境、安装 Python/Node 依赖，并启动前后端。

访问地址：

- 控制台：http://127.0.0.1:5175
- 智慧大屏：http://127.0.0.1:5175/bigscreen
- 后端文档：http://127.0.0.1:8002/docs

### 方式二：手动启动

后端：

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8002
```

前端：

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5175
```

## Docker 运行

```bash
docker compose up --build
```

默认访问：

- 前端：http://127.0.0.1:8080
- 后端：http://127.0.0.1:8000

## 环境变量

复制样例文件后按需填写：

```bash
copy .env.example backend\.env
```

常用配置：

```env
DOUBAO_API_KEY=
DOUBAO_VLM_ENABLED=1
DOUBAO_VLM_MODEL=
YOLO_MODEL_PATH=
YOLO_WORLD_ENABLED=1
YOLO_CONF_THRESHOLD=0.25
PUBLIC_BASE_URL=http://127.0.0.1:8002
PUBLIC_FRONTEND_URL=http://127.0.0.1:5175
```

说明：

- 不要把真实 `.env` 上传到 GitHub。
- 如果不配置豆包 API Key，平台仍可启动，本地检测和部分降级逻辑可用。
- 默认数据库是 SQLite，运行时会自动生成本地 `.db` 文件。

## GitHub 上传范围

本仓库只保留可复现运行所需文件：

- 保留：源码、依赖清单、Docker 配置、启动脚本、环境变量样例、必要模型权重。
- 排除：`node_modules`、`dist`、虚拟环境、真实 `.env`、SQLite 数据库、上传文件、报告输出、截图和临时文件。

## 常见问题

如果前端访问不到后端，确认后端端口和 `frontend/src/api.js` 中的 API 地址一致。

如果安装 Python 依赖较慢，建议使用国内镜像源或先安装 CPU 版 PyTorch 后再执行 `pip install -r requirements.txt`。
