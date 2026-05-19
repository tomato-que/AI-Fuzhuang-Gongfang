"""
FastAPI 应用入口。
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.assets import router as assets_router
from app.api.user_assets import router as user_assets_router
from app.api.ai_image import router as ai_image_router
from app.api.batches import router as batches_router
from app.api.tasks import router as tasks_router
from app.api.exports import router as exports_router
from app.api.system import router as system_router
from app.api.admin import router as admin_router
from app.api.restyle import router as restyle_router
from app.api.model_video import router as model_video_router
from app.api.history import router as history_router
from app.middleware.exception_handler import register_exception_handlers
from app.utils.minio_client import init_buckets

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url=None,
)

# 注册统一异常处理器
register_exception_handlers(app)

# CORS：开发阶段允许本地前端访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router)
app.include_router(assets_router)
app.include_router(user_assets_router)
app.include_router(ai_image_router)
app.include_router(batches_router)
app.include_router(tasks_router)
app.include_router(exports_router)
app.include_router(system_router)
app.include_router(admin_router)
app.include_router(restyle_router)
app.include_router(model_video_router)
app.include_router(history_router)


@app.get("/")
async def root():
    """根路径，返回 API 基本信息。"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health")
async def health_check():
    """健康检查接口，返回服务状态。"""
    return {"status": "ok", "version": settings.APP_VERSION}


@app.on_event("startup")
async def startup_event():
    """应用启动时执行：初始化 MinIO bucket。"""
    try:
        init_buckets()
    except Exception as e:
        print(f"[WARNING] MinIO 初始化失败（可能 MinIO 未启动）: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行。后续阶段将在此关闭数据库连接。"""
    pass
