"""
智能改款 API 接口。

用户端接口，需要登录认证。
"""

import json
from typing import List, Optional
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.db.session import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.models.asset import Asset
from app.models.restyle import RestyleJob, RestyleResult
from app.schemas.restyle import (
    RestyleJobCreate,
    RestyleJobResponse,
    RestyleJobListItem,
    RestyleJobListResponse,
    RestyleJobDetail,
    RestyleResultItem
)
from app.common.response import success_response, error_response
from app.common.enums import TaskStatus, AssetType, AssetSource
from app.exceptions.business import (
    ResourceNotFoundError,
    ResourceAccessDeniedError,
    TaskAlreadyExistsError,
    InvalidTaskStateError,
    ContentViolationError
)
from app.services.compliance_service import compliance_service
from app.workers.tasks import generate_restyle_job
from app.utils.minio_client import get_presigned_url
from app.core.config import settings

router = APIRouter(prefix="/api/user/restyle", tags=["user-restyle"])


@router.post("/jobs")
def create_restyle_job(
    request: RestyleJobCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    创建智能改款任务。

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
    is_compliant, reason = compliance_service.check_prompt(
        request.target_style or "",
        None
    )
    if not is_compliant:
        raise ContentViolationError(reason)

    # 检查元素列表
    if request.keep_elements:
        is_compliant, reason = compliance_service.check_elements(request.keep_elements)
        if not is_compliant:
            raise ContentViolationError(reason)

    if request.change_elements:
        is_compliant, reason = compliance_service.check_elements(request.change_elements)
        if not is_compliant:
            raise ContentViolationError(reason)

    if request.avoid_elements:
        is_compliant, reason = compliance_service.check_elements(request.avoid_elements)
        if not is_compliant:
            raise ContentViolationError(reason)

    # 3. 幂等性检查
    if request.idempotency_key:
        existing_job = db.query(RestyleJob).filter(
            RestyleJob.user_id == current_user.id,
            RestyleJob.idempotency_key == request.idempotency_key
        ).first()

        if existing_job:
            return success_response({
                "job_id": existing_job.id,
                "status": existing_job.status,
                "message": "任务已存在"
            })

    # 4. 创建任务
    job = RestyleJob(
        user_id=current_user.id,
        input_asset_id=request.input_asset_id,
        title=request.title,
        status=TaskStatus.QUEUED,
        garment_category=request.garment_category,
        restyle_type=request.restyle_type,
        target_style=request.target_style,
        target_color=request.target_color,
        fabric_description=request.fabric_description,
        keep_elements=json.dumps(request.keep_elements) if request.keep_elements else None,
        change_elements=json.dumps(request.change_elements) if request.change_elements else None,
        avoid_elements=json.dumps(request.avoid_elements) if request.avoid_elements else None,
        output_count=request.output_count,
        width=request.width,
        height=request.height,
        provider=request.provider,
        idempotency_key=request.idempotency_key
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    # 5. 提交到 Celery 队列
    generate_restyle_job.delay(job.id)

    return success_response({
        "job_id": job.id,
        "status": job.status,
        "message": "智能改款任务已创建"
    })


@router.get("/jobs")
def list_restyle_jobs(
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取当前用户的智能改款任务列表。

    支持分页和状态过滤。
    """
    query = db.query(RestyleJob).filter(RestyleJob.user_id == current_user.id)

    if status:
        query = query.filter(RestyleJob.status == status)

    total = query.count()

    jobs = query.order_by(desc(RestyleJob.created_at)).offset(
        (page - 1) * page_size
    ).limit(page_size).all()

    items = [
        RestyleJobListItem(
            job_id=job.id,
            title=job.title,
            status=job.status,
            garment_category=job.garment_category,
            restyle_type=job.restyle_type,
            output_count=job.output_count,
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
def get_restyle_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    获取智能改款任务详情。

    包含输入资产和所有结果图。
    """
    # 1. 查询任务
    job = db.query(RestyleJob).filter(RestyleJob.id == job_id).first()

    if not job:
        raise ResourceNotFoundError("任务", job_id)

    # 2. 校验所有权
    if job.user_id != current_user.id and current_user.role != "admin":
        raise ResourceAccessDeniedError("任务")

    # 3. 查询输入资产
    input_asset = db.query(Asset).filter(Asset.id == job.input_asset_id).first()

    # 4. 查询结果
    results = db.query(RestyleResult).filter(
        RestyleResult.job_id == job_id
    ).order_by(RestyleResult.index).all()

    result_items = []
    for r in results:
        preview_url = ""
        download_url = ""
        if r.output_asset_id:
            asset = db.query(Asset).filter(Asset.id == r.output_asset_id).first()
            if asset:
                preview_url = get_presigned_url(asset.bucket, asset.object_key, expires_seconds=3600)
                download_url = preview_url
        result_items.append(
            RestyleResultItem(
                result_id=r.id,
                asset_id=r.output_asset_id,
                preview_url=preview_url,
                download_url=download_url,
                width=r.width,
                height=r.height,
                quality_note=r.quality_note
            )
        )

    return success_response({
        "job_id": job.id,
        "status": job.status,
        "title": job.title,
        "garment_category": job.garment_category,
        "restyle_type": job.restyle_type,
        "input_asset": {
            "asset_id": input_asset.id if input_asset else None,
            "preview_url": f"/api/user/assets/{input_asset.id}/preview" if input_asset else None
        },
        "results": result_items,
        "error_message": job.error_message,
        "created_at": job.created_at.isoformat(),
        "finished_at": job.finished_at.isoformat() if job.finished_at else None
    })


@router.post("/jobs/{job_id}/retry")
def retry_restyle_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    重试失败的智能改款任务。

    只能重试 failed 状态的任务。
    """
    # 1. 查询任务
    job = db.query(RestyleJob).filter(RestyleJob.id == job_id).first()

    if not job:
        raise ResourceNotFoundError("任务", job_id)

    # 2. 校验所有权
    if job.user_id != current_user.id and current_user.role != "admin":
        raise ResourceAccessDeniedError("任务")

    # 3. 校验状态
    if job.status != TaskStatus.FAILED:
        raise InvalidTaskStateError(job.status, "重试")

    # 4. 校验重试次数
    if job.retry_count >= job.max_retries:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_response(
                "RETRY_LIMIT_EXCEEDED",
                "任务重试次数已达上限"
            )
        )

    # 5. 更新状态
    job.status = TaskStatus.QUEUED
    job.retry_count += 1
    job.error_code = None
    job.error_message = None
    db.commit()

    # 6. 重新提交到队列
    generate_restyle_job.delay(job.id)

    return success_response({
        "job_id": job.id,
        "status": job.status,
        "message": "任务已重新提交"
    })


@router.post("/jobs/{job_id}/cancel")
def cancel_restyle_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    取消智能改款任务。

    只能取消 queued 或 processing 状态的任务。
    """
    # 1. 查询任务
    job = db.query(RestyleJob).filter(RestyleJob.id == job_id).first()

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
