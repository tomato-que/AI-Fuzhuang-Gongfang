# backend

menswear-ai-studio 后端服务。

## 技术栈

- FastAPI + Uvicorn（Web 框架）
- SQLAlchemy + PostgreSQL（数据库）
- Celery + Redis（异步任务队列）
- MinIO（对象存储）
- Pillow（图片处理）

## 本地启动

### 1. 安装依赖

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 配置环境变量

确保项目根目录有 .env 文件（复制 .env.example 并修改）。

### 3. 启动服务

```bash
# 开发模式（带热重载）
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. 验证

打开浏览器访问 http://127.0.0.1:8000/health，应返回：

```json
{"status": "ok", "version": "0.1.0"}
```

API 文档：http://127.0.0.1:8000/docs

## 目录说明

```
backend/
├── app/
│   ├── main.py          # FastAPI 入口
│   ├── api/             # API 路由
│   ├── core/            # 配置、异常处理
│   │   └── config.py    # .env 配置读取
│   ├── db/              # 数据库连接和会话
│   ├── models/          # SQLAlchemy ORM 模型
│   ├── schemas/         # Pydantic 请求/响应模型
│   ├── services/        # 业务逻辑层
│   ├── providers/       # AI Provider（ComfyUI、OpenAI 等）
│   ├── workers/         # Celery 异步任务
│   └── utils/           # 工具函数
├── scripts/             # 初始化脚本
├── tests/               # 单元测试
└── requirements.txt     # Python 依赖
```
