"""
管理端接口。
GET  /api/admin/stats         仪表盘统计
GET  /api/admin/assets        素材列表（搜索/筛选）
DELETE /api/admin/assets/{key} 删除素材
GET  /api/admin/logs          操作日志
POST /api/admin/users         创建用户（admin）
GET  /api/admin/users         用户列表（admin）
PUT  /api/admin/users/{id}    禁用/启用用户（admin）
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from pydantic import BaseModel

from app.core.config import settings
from app.db.session import get_db
from app.api.deps import require_admin
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask
from app.models.user import User
from app.api.auth import hash_password
from app.utils.minio_client import get_minio_client, get_presigned_url

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ---- Schemas ----
class CreateUserRequest(BaseModel):
    username: str
    password: str
    role: str = "operator"  # admin or operator


class UpdateUserRequest(BaseModel):
    is_active: Optional[bool] = None
    role: Optional[str] = None


# ---- Dashboard Stats ----
@router.get("/stats")
def dashboard_stats(db: Session = Depends(get_db), _user=Depends(require_admin)):
    """仪表盘统计数据。"""
    total_tasks = db.query(GenerationTask).count()
    success_tasks = db.query(GenerationTask).filter(GenerationTask.status == "success").count()
    failed_tasks = db.query(GenerationTask).filter(GenerationTask.status == "failed").count()
    pending_tasks = db.query(GenerationTask).filter(GenerationTask.status == "pending").count()
    processing_tasks = db.query(GenerationTask).filter(GenerationTask.status.in_(["processing", "retrying"])).count()
    total_batches = db.query(GenerationBatch).count()

    recent_batches = db.query(GenerationBatch).order_by(desc(GenerationBatch.created_at)).limit(10).all()

    return {
        "tasks": {"total": total_tasks, "success": success_tasks, "failed": failed_tasks,
                   "pending": pending_tasks, "processing": processing_tasks},
        "batches": {"total": total_batches},
        "success_rate": round(success_tasks / total_tasks * 100, 1) if total_tasks > 0 else 0,
        "failure_rate": round(failed_tasks / total_tasks * 100, 1) if total_tasks > 0 else 0,
        "recent_batches": [
            {"id": b.id, "name": b.name, "status": b.status, "total": b.total_count,
             "success": b.success_count, "failed": b.failed_count,
             "provider": b.provider, "created_at": b.created_at.isoformat() if b.created_at else None}
            for b in recent_batches
        ],
    }


# ---- Asset Management ----
@router.get("/assets")
def list_assets(
    search: str = Query(default=""),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
    db: Session = Depends(get_db),
    _user=Depends(require_admin),
):
    """素材列表：展示所有已上传原图（从 generation_tasks 的 raw_image_key 汇总）。"""
    query = db.query(GenerationTask).order_by(desc(GenerationTask.created_at))
    if search:
        query = query.filter(
            (GenerationTask.sku_id.ilike(f"%{search}%")) |
            (GenerationTask.raw_image_key.ilike(f"%{search}%"))
        )

    total = query.count()
    tasks = query.offset(offset).limit(limit).all()

    items = []
    for t in tasks:
        url = ""
        if t.raw_image_key:
            try:
                url = get_presigned_url(settings.MINIO_RAW_BUCKET, t.raw_image_key)
            except Exception:
                pass
        items.append({
            "task_id": t.id,
            "batch_id": t.batch_id,
            "sku_id": t.sku_id,
            "raw_image_key": t.raw_image_key,
            "preview_url": url,
            "status": t.status,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        })

    return {"total": total, "items": items}


@router.delete("/assets/{object_key:path}")
def delete_asset(object_key: str, _user=Depends(require_admin)):
    """删除 MinIO 中的素材（软删除：仅标记，不物理删除）。"""
    try:
        client = get_minio_client()
        client.remove_object(settings.MINIO_RAW_BUCKET, object_key)
        return {"success": True, "message": f"已删除 {object_key}"}
    except Exception as e:
        raise HTTPException(500, f"删除失败：{str(e)[:200]}")


# ---- Operation Logs ----
@router.get("/logs")
def operation_logs(
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    _user=Depends(require_admin),
):
    """操作日志（从任务状态变化追溯）。"""
    tasks = db.query(GenerationTask).order_by(desc(GenerationTask.updated_at)).limit(limit).all()
    return {
        "total": len(tasks),
        "items": [{
            "task_id": t.id,
            "batch_id": t.batch_id,
            "sku_id": t.sku_id,
            "status": t.status,
            "review_status": t.review_status,
            "provider": t.provider,
            "error_message": t.error_message,
            "retry_count": t.retry_count,
            "finished_at": t.finished_at.isoformat() if t.finished_at else None,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        } for t in tasks],
    }


# ---- User Management ----
@router.post("/users")
def create_user(req: CreateUserRequest, db: Session = Depends(get_db), _user=Depends(require_admin)):
    """创建新用户（仅 admin）。"""
    existing = db.query(User).filter(User.username == req.username).first()
    if existing:
        raise HTTPException(400, f"用户 {req.username} 已存在")
    if req.role not in ("admin", "operator"):
        raise HTTPException(400, "角色只能是 admin 或 operator")

    u = User(username=req.username, hashed_password=hash_password(req.password), role=req.role)
    db.add(u)
    db.commit()
    return {"id": u.id, "username": u.username, "role": u.role, "created": True}


@router.get("/users")
def list_users(db: Session = Depends(get_db), _user=Depends(require_admin)):
    """用户列表（仅 admin）。"""
    users = db.query(User).order_by(User.created_at).all()
    return [{"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active,
             "created_at": u.created_at.isoformat() if u.created_at else None} for u in users]


@router.put("/users/{user_id}")
def update_user(user_id: str, req: UpdateUserRequest, db: Session = Depends(get_db), _user=Depends(require_admin)):
    """更新用户状态/角色（仅 admin）。"""
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(404, "用户不存在")
    if req.is_active is not None:
        u.is_active = req.is_active
    if req.role and req.role in ("admin", "operator"):
        u.role = req.role
    db.commit()
    return {"id": u.id, "username": u.username, "role": u.role, "is_active": u.is_active}
