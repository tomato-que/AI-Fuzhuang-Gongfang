"""
任务管理接口。
GET   /api/tasks/{task_id}         任务详情
POST  /api/tasks/{task_id}/retry   手动重试
POST  /api/tasks/{task_id}/review  人工审核
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.db.session import get_db
from app.api.deps import require_operator_or_admin, optional_user
from app.models.task import GenerationTask
from app.workers.tasks import generate_image_task
from app.services.batch_stats_service import refresh_batch_stats

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

ALLOWED_REVIEW_STATUSES = {"pending", "approved", "rejected", "needs_retry", "needs_manual_edit"}
RETRY_ALLOWED_STATUSES = {"failed", "retrying", "cancelled"}


class ReviewRequest(BaseModel):
    review_status: str = Field(..., description="pending/approved/rejected/needs_retry/needs_manual_edit")
    review_notes: str = Field(default="", max_length=1000)


# ---- Endpoints ----

@router.get("/{task_id}")
def get_task(task_id: str, db: Session = Depends(get_db), _user=Depends(optional_user)):
    """查询单个任务详情。"""
    task = db.query(GenerationTask).filter(GenerationTask.id == task_id).first()
    if not task:
        raise HTTPException(404, "任务不存在")
    return _task_to_dict(task)


@router.post("/{task_id}/retry")
def retry_task(task_id: str, db: Session = Depends(get_db), _user=Depends(require_operator_or_admin)):
    """手动重试任务。允许重试 failed/retrying/cancelled 状态的任务。"""
    task = db.query(GenerationTask).filter(GenerationTask.id == task_id).first()
    if not task:
        raise HTTPException(404, "任务不存在")

    if task.status == "processing":
        raise HTTPException(400, "任务正在处理中，请等待完成后再重试")

    if task.status not in RETRY_ALLOWED_STATUSES and not (
        task.status == "success" and task.review_status == "needs_retry"
    ):
        raise HTTPException(400, f"任务当前状态为 '{task.status}'，不允许重试")

    # 重置任务
    task.status = "pending"
    task.error_category = None
    task.error_message = None
    task.review_status = "pending"
    task.review_notes = None
    # 不重置 retry_count，保留历史记录
    db.commit()

    # 重新投递
    generate_image_task.delay(task_id)
    refresh_batch_stats(task.batch_id)

    return {"task_id": task_id, "status": "pending", "message": "任务已重新投递到生成队列"}


@router.post("/{task_id}/review")
def review_task(
    task_id: str,
    body: ReviewRequest,
    db: Session = Depends(get_db),
    _user=Depends(require_operator_or_admin),
):
    """人工审核生成结果。"""
    if body.review_status not in ALLOWED_REVIEW_STATUSES:
        raise HTTPException(
            400,
            f"不支持的审核状态：{body.review_status}。允许：{', '.join(ALLOWED_REVIEW_STATUSES)}",
        )

    task = db.query(GenerationTask).filter(GenerationTask.id == task_id).first()
    if not task:
        raise HTTPException(404, "任务不存在")

    if task.status != "success":
        raise HTTPException(400, f"只能审核成功的任务，当前状态：{task.status}")

    task.review_status = body.review_status
    task.review_notes = body.review_notes or None
    db.commit()

    result = _task_to_dict(task)
    if body.review_status == "needs_retry":
        result["hint"] = "可使用 POST /api/tasks/{task_id}/retry 重新生成"

    return result


# ---- Serializer ----

def _task_to_dict(t: GenerationTask) -> dict:
    return {
        "id": t.id,
        "batch_id": t.batch_id,
        "sku_id": t.sku_id,
        "raw_image_key": t.raw_image_key,
        "processed_image_key": t.processed_image_key,
        "generated_image_key": t.generated_image_key,
        "normalized_image_key": t.normalized_image_key,
        "workflow_template": t.workflow_template,
        "workflow_version": t.workflow_version,
        "provider": t.provider,
        "provider_version": t.provider_version,
        "provider_task_id": t.provider_task_id,
        "model_name": t.model_name,
        "prompt": t.prompt,
        "negative_prompt": t.negative_prompt,
        "seed": t.seed,
        "width": t.width,
        "height": t.height,
        "output_format": t.output_format,
        "output_quality": t.output_quality,
        "resize_mode": t.resize_mode,
        "background_color": t.background_color,
        "normalized_width": t.normalized_width,
        "normalized_height": t.normalized_height,
        "normalized_format": t.normalized_format,
        "status": t.status,
        "retry_count": t.retry_count,
        "max_retries": t.max_retries,
        "error_category": t.error_category,
        "error_message": t.error_message,
        "quality_score": t.quality_score,
        "quality_notes": t.quality_notes,
        "review_status": t.review_status,
        "review_notes": t.review_notes,
        "started_at": t.started_at.isoformat() if t.started_at else None,
        "finished_at": t.finished_at.isoformat() if t.finished_at else None,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    }
