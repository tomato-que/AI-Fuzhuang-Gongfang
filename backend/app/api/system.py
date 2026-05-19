"""
系统管理接口。
GET  /api/system/health        全系统健康检查
GET  /api/system/lock-status   锁屏状态查询
POST /api/system/lock          紧急锁屏（admin）
POST /api/system/unlock        解除锁屏（admin）
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc, func
import httpx

from app.core.config import settings
from app.db.session import get_db
from app.api.deps import get_current_user, require_admin
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask

router = APIRouter(prefix="/api/system", tags=["system"])

# 全局锁屏状态（进程内存）
_lock_state: dict = {"locked": False, "locked_at": None, "locked_by": None, "reason": ""}


@router.get("/health")
def system_health(db: Session = Depends(get_db)):
    """全系统健康检查。"""
    checks = {}

    # 1. 数据库
    try:
        db.execute(func.now())
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "unreachable"

    # 2. Redis / Celery
    try:
        from app.workers.celery_app import celery_app
        ping = celery_app.control.ping(timeout=2)
        checks["celery"] = "ok" if ping else "no_workers"
    except Exception:
        checks["celery"] = "unreachable"

    # 3. MinIO
    try:
        from app.utils.minio_client import get_minio_client
        client = get_minio_client()
        client.list_buckets()
        checks["minio"] = "ok"
    except Exception:
        checks["minio"] = "unreachable"

    # 4. ComfyUI
    try:
        with httpx.Client(timeout=3) as c:
            r = c.get(f"{settings.COMFYUI_BASE_URL}/system_stats")
            checks["comfyui"] = "ok" if r.status_code == 200 else f"status_{r.status_code}"
    except Exception:
        checks["comfyui"] = "offline"

    # 统计
    total_tasks = db.query(GenerationTask).count()
    success_tasks = db.query(GenerationTask).filter(GenerationTask.status == "success").count()
    failed_tasks = db.query(GenerationTask).filter(GenerationTask.status == "failed").count()
    pending_tasks = db.query(GenerationTask).filter(GenerationTask.status == "pending").count()
    processing_tasks = db.query(GenerationTask).filter(GenerationTask.status.in_(["processing", "retrying"])).count()
    total_batches = db.query(GenerationBatch).count()

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": settings.APP_VERSION,
        "checks": checks,
        "stats": {
            "total_tasks": total_tasks,
            "success_tasks": success_tasks,
            "failed_tasks": failed_tasks,
            "pending_tasks": pending_tasks,
            "processing_tasks": processing_tasks,
            "total_batches": total_batches,
            "success_rate": round(success_tasks / total_tasks * 100, 1) if total_tasks > 0 else 0,
            "failure_rate": round(failed_tasks / total_tasks * 100, 1) if total_tasks > 0 else 0,
        },
    }


@router.get("/lock-status")
def lock_status():
    """查询当前锁屏状态（所有客户端轮询此接口）。"""
    return _lock_state


@router.get("/config")
def system_config():
    """公开的系统配置（前端用于展示限制信息）。"""
    return {
        "max_batch_items": settings.MAX_BATCH_ITEMS,
        "max_concurrent_tasks": settings.MAX_CONCURRENT_TASKS,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "default_provider": settings.DEFAULT_PROVIDER,
    }


@router.post("/lock")
def lock_clients(reason: str = "系统维护中，请稍候...", user=Depends(require_admin)):
    """紧急锁屏所有客户端。"""
    _lock_state["locked"] = True
    _lock_state["locked_at"] = datetime.now(timezone.utc).isoformat()
    _lock_state["locked_by"] = user.username
    _lock_state["reason"] = reason
    return {"success": True, "message": "所有客户端已锁屏", "lock_state": _lock_state}


@router.post("/unlock")
def unlock_clients(user=Depends(require_admin)):
    """解除锁屏。"""
    _lock_state["locked"] = False
    _lock_state["locked_at"] = None
    _lock_state["locked_by"] = None
    _lock_state["reason"] = ""
    return {"success": True, "message": "锁屏已解除"}
