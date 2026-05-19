"""
用户历史记录接口。
GET /api/user/history     查询当前用户最近 7 天的生成记录
DELETE /api/user/history/{task_id}  删除单条记录及 MinIO 文件
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.db.session import get_db
from app.api.user_deps import get_current_end_user
from app.models.task import GenerationTask
from app.models.user import User
from app.utils.minio_client import get_presigned_url, get_minio_client
from app.core.config import settings

router = APIRouter(prefix="/api/user", tags=["user-history"])

HISTORY_RETENTION_DAYS = 7


@router.get("/history")
def get_my_history(
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db),
):
    """查询当前用户最近 7 天的生成记录（仅成功的）。"""
    cutoff = datetime.now(timezone.utc) - timedelta(days=HISTORY_RETENTION_DAYS)

    query = db.query(GenerationTask).filter(
        GenerationTask.user_id == current_user.id,
        GenerationTask.status == "success",
        GenerationTask.created_at >= cutoff,
    ).order_by(desc(GenerationTask.created_at))

    total = query.count()
    tasks = query.offset(offset).limit(limit).all()

    items = []
    for t in tasks:
        url = ""
        if t.generated_image_key:
            url = get_presigned_url(settings.MINIO_GENERATED_BUCKET, t.generated_image_key)
        items.append({
            "task_id": t.id,
            "sku_label": t.sku_id or "",
            "output_url": url,
            "output_width": t.normalized_width or t.width or 0,
            "output_height": t.normalized_height or t.height or 0,
            "output_format": t.normalized_format or t.output_format or "",
            "prompt": t.prompt or "",
            "created_at": t.created_at.isoformat() if t.created_at else "",
        })

    return {
        "total": total,
        "items": items,
        "retention_days": HISTORY_RETENTION_DAYS,
    }


@router.delete("/history/{task_id}")
def delete_history_item(
    task_id: str,
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db),
):
    """删除用户的一条生成记录及其 MinIO 文件。"""
    task = db.query(GenerationTask).filter(
        GenerationTask.id == task_id,
        GenerationTask.user_id == current_user.id,
    ).first()

    if not task:
        raise HTTPException(404, "记录不存在")

    # 删除 MinIO 文件
    client = get_minio_client()
    keys = [k for k in (task.raw_image_key, task.processed_image_key,
                        task.generated_image_key, task.normalized_image_key) if k]
    for key in keys:
        bucket = settings.MINIO_GENERATED_BUCKET if "generated" in key or "normalized" in key else (
            settings.MINIO_PROCESSED_BUCKET if "processed" in key else settings.MINIO_RAW_BUCKET)
        try:
            client.remove_object(bucket, key)
        except Exception:
            pass

    db.delete(task)
    db.commit()
    return {"message": "已删除"}
