# Windows 11 本地启动指南

新手友好版。按步骤操作即可在本地电脑上跑完整系统。

## 前置软件

| 软件 | 最低版本 | 安装方法 |
|------|----------|----------|
| Python | 3.10+ | [python.org](https://www.python.org/downloads/) |
| Node.js | 20+ | [nodejs.org](https://nodejs.org/) |
| Docker Desktop | 最新 | [docker.com](https://www.docker.com/products/docker-desktop/) |
| Git | 任意 | [git-scm.com](https://git-scm.com/) |

## 步骤 1：克隆项目

```powershell
cd d:\MySoftware\ClaudeProjects
# 已有项目目录则跳过
```

## 步骤 2：启动 Docker 基础服务

```powershell
cd menswear-ai-studio
docker compose up -d
```

验证：

```powershell
docker compose ps
```

应该看到 3 个容器都是 healthy：
- `menswear-postgres` (5432)
- `menswear-redis` (6380)
- `menswear-minio` (9002 API / 9003 Console)

## 步骤 3：创建环境变量

```powershell
copy .env.example .env
# 根据需要修改 .env，第一次可以不改
```

## 步骤 4：安装 Python 依赖

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

如果安装失败（代理问题），临时关闭系统代理：

```powershell
# 搜索 "Internet 选项" → 连接 → 局域网设置 → 取消代理
pip install -r requirements.txt
# 恢复代理设置
```

## 步骤 5：初始化数据库

```powershell
cd backend
set PYTHONPATH=.
python scripts/init_db.py
```

输出：
```
数据库表创建完成。
默认管理员已创建：admin
默认密码：change_me_please
```

## 步骤 6：启动后端

```powershell
cd backend
set PYTHONPATH=.
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

打开 `http://127.0.0.1:8001/docs` 验证。

## 步骤 7：启动 Celery Worker（新终端）

```powershell
cd backend
set PYTHONPATH=.
celery -A app.workers.celery_app.celery_app worker --loglevel=info --pool=solo
```

## 步骤 8：启动前端（新终端）

```powershell
cd frontend
npm install
npm run dev
```

打开 `http://127.0.0.1:5173/` 查看用户端。

## 常见问题

### Docker Desktop 启动失败

确保 BIOS 中启用了虚拟化（VT-x/AMD-V）。
Windows 功能中需要启用 Hyper-V 或 WSL2。

### 端口被占用

- 5432 → 检查是否有其他 PostgreSQL
- 6380 → 本系统使用，一般不会冲突
- 9002 → 如果冲突，修改 docker-compose.yml 和 .env
- 8001 → 如果冲突，`--port 8002`

### pip 安装超时

使用清华镜像：

```powershell
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn
```

### Celery 启动报错

Windows 下必须加 `--pool=solo`，否则多进程会失败。
