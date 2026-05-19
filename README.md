# AI 服装工坊

男装电商 AI 模特图批量生成后台。

> **⚠️ 禁止商用声明**：本项目仅供学习、研究和个人非商业用途。未经授权，**严禁用于任何商业用途**，包括但不限于商业服务、SaaS 平台、付费 API、商业代运营等。如需商用授权，请联系作者另行协商。

## 项目简介

上传男装衣服图片 → AI 自动生成电商模特图 → 人工审核 → 批量导出。

**第一阶段**使用本地 ComfyUI 作为生图引擎，同时预留 OpenAI、Gemini、即梦、Kling 等第三方 Provider 接口。

## 快速启动

```bash
# 1. 启动基础服务
docker compose up -d

# 2. 配置环境
copy .env.example .env

# 3. 安装依赖
cd backend && pip install -r requirements.txt

# 4. 初始化数据库
set PYTHONPATH=. && python scripts/init_db.py

# 5. 启动后端
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001

# 6. 启动 Celery Worker（新终端）
celery -A app.workers.celery_app.celery_app worker --loglevel=info --pool=solo

# 7. 启动前端（新终端）
cd frontend && npm install && npm run dev
```

访问：
- 用户端：http://127.0.0.1:5173/
- 管理端：http://127.0.0.1:5173/admin
- API 文档：http://127.0.0.1:8001/docs

默认账户：`admin` / `change_me_please`

## 技术栈

| 组件 | 技术 |
|------|------|
| 后端框架 | FastAPI (Python) |
| 数据库 | PostgreSQL 16 |
| 消息队列 | Redis 7 + Celery |
| 对象存储 | MinIO |
| 图片处理 | Pillow |
| AI 引擎 | ComfyUI（MockProvider 可选） |
| 前端 | React 19 + Vite 8 |
| 容器 | Docker Compose |

## 目录结构

```
menswear-ai-studio/
├── backend/app/
│   ├── api/         # API 路由 (auth/batches/tasks/exports/assets/ai_image)
│   ├── core/        # 配置
│   ├── db/          # 数据库
│   ├── models/      # ORM 模型 (User/Batch/Task/ProviderConfig)
│   ├── schemas/     # Pydantic 模型
│   ├── services/    # 业务逻辑 (预处理/标准化/质量检查/统计)
│   ├── providers/   # AI Provider (Mock/ComfyUI/OpenAI/Gemini/即梦/Kling)
│   ├── workers/     # Celery 异步任务
│   └── utils/       # MinIO 客户端
├── frontend/src/
│   ├── user/        # 用户端页面
│   ├── admin/       # 管理员端页面
│   └── shared/      # 共享组件
├── comfy-workflows/ # ComfyUI 工作流模板
├── docs/            # 文档
├── docker-compose.yml
└── .env.example
```

## 核心功能

- 图片上传 + 自动预处理（EXIF修复、RGB转换、大图缩放）
- 批量生成任务 + Celery 异步队列
- 文生图 / 图生图 双模式
- 输出尺寸、格式、质量可配置
- 失败自动重试 + 手动重试
- 图片标准化（contain/crop、jpg/png/webp）
- 质量检查（尺寸/格式/空白检测）
- 人工审核（通过/驳回/重试/修图）
- 批量导出 zip + CSV 报告

## Provider 支持

| Provider | 状态 | 说明 |
|----------|------|------|
| Mock | ✅ | 本地测试 |
| ComfyUI | ✅ | 本地/远程 GPU |
| OpenAI | 预留 | 待接入 |
| Gemini | 预留 | 待接入 |
| 即梦 | 预留 | 待接入 |
| Kling | 预留 | 待接入 |

## 文档

| 文档 | 说明 |
|------|------|
| [本地启动](docs/setup_local_windows.md) | Windows 从零启动 |
| [项目概览](docs/project_overview.md) | 系统功能介绍 |
| [ComfyUI 接入](docs/comfyui_integration.md) | ComfyUI 配置指南 |
| [Provider 路线](docs/provider_integration_roadmap.md) | Provider 扩展计划 |
| [错误处理](docs/error_handling_guide.md) | 常见错误和解决 |
| [私有部署](docs/private_deployment.md) | 服务器/云GPU 部署 |
| [部署路线](docs/deployment_roadmap.md) | 三阶段部署规划 |
| [洁净室声明](docs/legal_clean_room_note.md) | 版权合规 |
| [商用清单](docs/commercial_compliance_checklist.md) | 商用前检查 |

## 常用命令

```bash
# Docker
docker compose up -d          # 启动服务
docker compose ps              # 查看状态
docker compose down            # 停止服务

# 后端
uvicorn app.main:app --reload  # 开发模式
celery -A app.workers.celery_app.celery_app worker --loglevel=info --pool=solo

# 前端
npm run dev                    # 开发模式
npm run build                  # 生产构建

# 测试
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8001/api/batches
```

## 新手注意事项

1. 所有 Provider API Key 只放后端 .env
2. ComfyUI 不暴露给前端，所有 AI 调用经后端
3. 生产环境必须修改默认密码和 JWT_SECRET_KEY
4. .env 不要提交到 Git
5. Windows 下 Celery 必须加 `--pool=solo`
