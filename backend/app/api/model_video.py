"""
模特视频 API 接口。

用户端接口，需要登录认证。
"""

from typing import Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.db.session import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.asset import Asset
from app.models.model_video import ModelVideoJob, ModelVideoResult
from app.schemas.model_video import (
    ModelVideoJobCreate,
    ModelVideoJobResponse,
    ModelVideoJobListItem,
    ModelVideoJobListResponse,
    ModelVideoJobDetail,
    ModelVideoResultDetail
)
from app.common.response import success_response
from app.common.enums import TaskStatus
from app.exceptions.business import (
    ResourceNotFoundError,
    ResourceAccessDeniedError,
    InvalidTaskStateError,
    ContentViolationError
)
from app.services.compliance_service import compliance_service
from app.workers.tasks import generate_model_video_job
from app.utils.minio_client import get_presigned_url

router = APIRouter(prefix="/api/user/model-videos", tags=["user-model-videos"])


@router.post("/jobs")
def create_model_video_job(
    request: ModelVideoJobCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    创建模特视频任务。

    校验：
    - input_asset_id 必须属于当前用户
    - 合规检查（敏感词过滤）
    - 幂等性检查
    """
    # 1. 校验输入资产所有权
    input_asset = db.query(Asset).filter(
        Asset.id == request.input_asset_id,
        Asset.user_id == current_user.id
    ).first()

    if not input_asset:
        raise ResourceNotFoundError("资产", request.input_asset_id)

    # 2. 合规检查
    if request.prompt:
        is_compliant, reason = compliance_service.check_prompt(
            request.prompt,
            request.negative_prompt
        )
        if not is_compliant:
            raise ContentViolationError(reason)

    # 3. 幂等性检查
    if request.idempotency_key:
        existing_job = db.query(ModelVideoJob).filter(
            ModelVideoJob.user_id == current_user.id,
            ModelVideoJob.idempotency_key == request.idempotency_key
        ).first()

        if existing_job:
            return success_response({
                "job_id": existing_job.id,
                "status": existing_job.status,
                "message": "任务已存在"
            })

    # 4. 创建任务
    job = ModelVideoJob(
        user_id=current_user.id,
        input_asset_id=request.input_asset_id,
        title=request.title,
        status=TaskStatus.QUEUED,
        model_template_id=request.model_template_id,
        video_type=request.video_type,
        scene_style=request.scene_style,
        motion_preset=request.motion_preset,
        duration_seconds=request.duration_seconds,
        aspect_ratio=request.aspect_ratio,
        width=request.width,
        height=request.height,
        fps=request.fps,
        prompt=request.prompt,
        negative_prompt=request.negative_prompt,
        provider=request.provider,
        idempotency_key=request.idempotency_key
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    # 5. 提交到 Celery 队列
    generate_model_video_job.delay(job.id)

    return success_response({
        "job_id": job.id,
        "status": job.status,
        "message": "模特视频任务已创建"
    })


@router.get("/jobs")
def list_model_video_jobs(
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取当前用户的模特视频任务列表。

    支持分页和状态过滤。
    """
    query = db.query(ModelVideoJob).filter(ModelVideoJob.user_id == current_user.id)

    if status:
        query = query.filter(ModelVideoJob.status == status)

    total = query.count()

    jobs = query.order_by(desc(ModelVideoJob.created_at)).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    items = [
        ModelVideoJobListItem(
            job_id=job.id,
            title=job.title,
            status=job.status,
            video_type=job.video_type,
            motion_preset=job.motion_preset,
            duration_seconds=job.duration_seconds,
            created_at=job.created_at.isoformat(),
            finished_at=job.finished_at.isoformat() if job.finished_at else None
        )
        for job in jobs
    ]

    return success_response({
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size
    })


@router.get("/jobs/{job_id}")
def get_model_video_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取模特视频任务详情。

    包含输入资产和视频结果。
    """
    # 1. 查询任务
    job = db.query(ModelVideoJob).filter(ModelVideoJob.id == job_id).first()

    if not job:
        raise ResourceNotFoundError("任务", job_id)

    # 2. 校验所有权
    if job.user_id != current_user.id and current_user.role != "admin":
        raise ResourceAccessDeniedError("任务")

    # 3. 查询输入资产
    input_asset = db.query(Asset).filter(Asset.id == job.input_asset_id).first()

    # 4. 查询结果
    result = db.query(ModelVideoResult).filter(
        ModelVideoResult.job_id == job_id
    ).first()

    result_detail = None
    if result:
        video_url = ""
        cover_url = ""
        if result.video_asset_id:
            video_asset = db.query(Asset).filter(Asset.id == result.video_asset_id).first()
            if video_asset:
                video_url = get_presigned_url(video_asset.bucket, video_asset.object_key, expires_seconds=3600)
        if result.cover_asset_id:
            cover_asset = db.query(Asset).filter(Asset.id == result.cover_asset_id).first()
            if cover_asset:
                cover_url = get_presigned_url(cover_asset.bucket, cover_asset.object_key, expires_seconds=3600)
        result_detail = ModelVideoResultDetail(
            video_asset_id=result.video_asset_id,
            cover_asset_id=result.cover_asset_id,
            video_url=video_url,
            cover_url=cover_url,
            duration_seconds=result.duration_seconds,
            width=result.width,
            height=result.height,
            fps=result.fps,
            file_size=result.file_size
        )

    return success_response({
        "job_id": job.id,
        "status": job.status,
        "title": job.title,
        "video_type": job.video_type,
        "motion_preset": job.motion_preset,
        "input_asset": {
            "asset_id": input_asset.id if input_asset else None,
            "preview_url": f"/api/user/assets/{input_asset.id}/preview" if input_asset else None
        },
        "result": result_detail,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat(),
        "finished_at": job.finished_at.isoformat() if job.finished_at else None
    })


@router.post("/jobs/{job_id}/retry")
def retry_model_video_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    重试失败的模特视频任务。

    只能重试 failed 状态的任务。
    """
    # 1. 查询任务
    job = db.query(ModelVideoJob).filter(ModelVideoJob.id == job_id).first()

    if not job:
        raise ResourceNotFoundError("任务", job_id)

    # 2. 校验所有权
    if job.user_id != current_user.id and current_user.role != "admin":
        raise ResourceAccessDeniedError("任务")

    # 3. 校验状态
    if job.status != TaskStatus.FAILED:
        raise InvalidTaskStateError(job.status, "重试")

    # 4. 检查重试次数
    if job.retry_count >= job.max_retries:
        return success_response({
            "job_id": job.id,
            "status": job.status,
            "message": "任务重试次数已达上限"
        })

    # 5. 更新状态
    job.status = TaskStatus.QUEUED
    job.retry_count += 1
    job.error_code = None
    job.error_message = None
    db.commit()

    # 6. 重新提交到队列
    generate_model_video_job.delay(job.id)

    return success_response({
        "job_id": job.id,
        "status": job.status,
        "message": "任务已重新提交"
    })


@router.post("/jobs/{job_id}/cancel")
def cancel_model_video_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    取消模特视频任务。

    只能取消 queued 或 processing 状态的任务。
    """
    # 1. 查询任务
    job = db.query(ModelVideoJob).filter(ModelVideoJob.id == job_id).first()

    if not job:
        raise ResourceNotFoundError("任务", job_id)

    # 2. 校验所有权
    if job.user_id != current_user.id and current_user.role != "admin":
        raise ResourceAccessDeniedError("任务")

    # 3. 校验状态
    if job.status not in [TaskStatus.QUEUED, TaskStatus.PROCESSING]:
        raise InvalidTaskStateError(job.status, "取消")

    # 4. 更新状态
    job.status = TaskStatus.CANCELLED
    job.finished_at = datetime.now(timezone.utc)
    db.commit()

    return success_response({
        "job_id": job.id,
        "status": job.status,
        "message": "任务已取消"
    })
