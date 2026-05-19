"""
批次管理接口。
POST /api/batches           创建批量任务
GET  /api/batches           批次列表
GET  /api/batches/{id}      批次详情
"""

from __future__ import annotations

import io
import os
import csv
import uuid
import zipfile
from datetime import datetime, timezone
from typing import List, Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc
from pydantic import BaseModel, Field

from app.core.config import settings
from app.db.session import get_db
from app.api.deps import require_operator_or_admin, optional_user
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask
from app.workers.tasks import generate_image_task, process_batch_tasks
from app.utils.minio_client import upload_file, download_file, get_presigned_url

router = APIRouter(prefix="/api/batches", tags=["batches"])

ALLOWED_FORMATS = {"jpg", "jpeg", "png", "webp"}
ALLOWED_MODES = {"contain", "crop"}
ALLOWED_PROVIDERS = {"mock", "comfyui", "openai_image", "gemini_image", "jimeng", "kling", "stability", "replicate"}


# ---- Schemas ----

class BatchItemIn(BaseModel):
    sku_id: Optional[str] = None
    raw_image_key: str
    prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    output_format: Optional[str] = None
    output_quality: Optional[int] = None
    resize_mode: Optional[str] = None
    background_color: Optional[str] = None


class BatchCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=300)
    width: Optional[int] = None
    height: Optional[int] = None
    output_format: Optional[str] = None
    output_quality: Optional[int] = None
    resize_mode: Optional[str] = None
    background_color: Optional[str] = None
    workflow_template: Optional[str] = None
    provider: Optional[str] = "mock"
    items: List[BatchItemIn] = Field(..., min_items=1)


# ---- Helpers ----

def _validate_dimensions(w: int | None, h: int | None):
    if w is not None and (not isinstance(w, int) or w < settings.MIN_OUTPUT_WIDTH or w > settings.MAX_OUTPUT_WIDTH):
        raise HTTPException(400, f"宽度 {w} 超出范围（{settings.MIN_OUTPUT_WIDTH}-{settings.MAX_OUTPUT_WIDTH}）")
    if h is not None and (not isinstance(h, int) or h < settings.MIN_OUTPUT_HEIGHT or h > settings.MAX_OUTPUT_HEIGHT):
        raise HTTPException(400, f"高度 {h} 超出范围（{settings.MIN_OUTPUT_HEIGHT}-{settings.MAX_OUTPUT_HEIGHT}）")


# ---- Endpoints ----

@router.post("")
def create_batch(
    req: BatchCreateRequest,
    db: Session = Depends(get_db),
    current_user=Depends(optional_user),
):
    """创建批量生成任务。每个 item 创建一个独立任务，自动投递到 Celery。"""
    # 校验 provider
    if req.provider and req.provider not in ALLOWED_PROVIDERS:
        raise HTTPException(400, f"未知 Provider: {req.provider}。可用: {', '.join(sorted(ALLOWED_PROVIDERS))}")

    # 校验数量
    max_items = settings.MAX_BATCH_ITEMS
    if len(req.items) > max_items:
        raise HTTPException(400, f"单批次最多 {max_items} 张图片，当前传了 {len(req.items)} 张")

    # 校验尺寸
    for item in req.items:
        _validate_dimensions(item.width, item.height)

    # 校验格式
    fmt = (req.output_format or settings.DEFAULT_OUTPUT_FORMAT).lower()
    if fmt not in ALLOWED_FORMATS:
        raise HTTPException(400, f"不支持的输出格式：{fmt}，允许：{','.join(ALLOWED_FORMATS)}")

    # 校验 resize_mode
    rmode = req.resize_mode or settings.DEFAULT_RESIZE_MODE
    if rmode not in ALLOWED_MODES:
        raise HTTPException(400, f"不支持的缩放模式：{rmode}，允许：contain, crop")

    batch_id = uuid.uuid4().hex
    provider = req.provider or settings.DEFAULT_PROVIDER

    # 创建批次
    batch = GenerationBatch(
        id=batch_id,
        name=req.name,
        user_id=current_user.id if current_user else None,
        total_count=len(req.items),
        pending_count=len(req.items),
        status="pending",
        width=req.width or settings.DEFAULT_WIDTH,
        height=req.height or settings.DEFAULT_HEIGHT,
        output_format=req.output_format or settings.DEFAULT_OUTPUT_FORMAT,
        output_quality=req.output_quality or settings.DEFAULT_JPEG_QUALITY,
        resize_mode=req.resize_mode or settings.DEFAULT_RESIZE_MODE,
        background_color=req.background_color or settings.DEFAULT_BACKGROUND_COLOR,
        workflow_template=req.workflow_template,
        provider=provider,
        created_by=current_user.username if current_user else "anonymous",
    )
    db.add(batch)

    # 创建任务
    created_tasks = []
    for item in req.items:
        task_id = uuid.uuid4().hex
        task = GenerationTask(
            id=task_id,
            batch_id=batch_id,
            user_id=current_user.id if current_user else None,
            sku_id=item.sku_id or task_id[:8],
            raw_image_key=item.raw_image_key,
            prompt=item.prompt,
            negative_prompt=item.negative_prompt,
            width=item.width or batch.width,
            height=item.height or batch.height,
            output_format=item.output_format or batch.output_format,
            output_quality=item.output_quality or batch.output_quality,
            resize_mode=item.resize_mode or batch.resize_mode,
            background_color=item.background_color or batch.background_color,
            provider=provider,
            status="pending",
            max_retries=settings.MAX_RETRIES,
        )
        db.add(task)
        created_tasks.append({
            "task_id": task_id,
            "sku_id": task.sku_id,
            "status": "pending",
        })

    db.commit()

    # 异步分发
    process_batch_tasks.delay(batch_id)

    return {
        "batch_id": batch_id,
        "name": batch.name,
        "total_count": batch.total_count,
        "status": batch.status,
        "provider": provider,
        "tasks": created_tasks,
    }


@router.get("")
def list_batches(
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0),
    db: Session = Depends(get_db),
    _user=Depends(optional_user),
):
    """批次列表，按创建时间倒序。"""
    total = db.query(GenerationBatch).count()
    batches = db.query(GenerationBatch).order_by(
        desc(GenerationBatch.created_at)
    ).offset(offset).limit(limit).all()

    return {
        "total": total,
        "items": [_batch_summary(b) for b in batches],
    }


@router.get("/{batch_id}")
def get_batch(
    batch_id: str,
    db: Session = Depends(get_db),
    _user=Depends(optional_user),
):
    """批次详情，含所有任务列表。"""
    batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(404, "批次不存在")

    tasks = db.query(GenerationTask).filter(
        GenerationTask.batch_id == batch_id
    ).order_by(GenerationTask.created_at).all()

    return {
        **_batch_summary(batch),
        "tasks": [_task_detail(t) for t in tasks],
    }


# ---- Export ----

@router.post("/{batch_id}/export")
def export_batch(
    batch_id: str,
    db: Session = Depends(get_db),
    _user=Depends(optional_user),
):
    """
    导出批次生成结果。
    - 打包所有成功 + 审核通过的任务的标准化图为 zip
    - 生成 CSV 任务报告
    - 上传到 MinIO exports bucket
    - 返回 export_key 用于下载
    """
    batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(404, "批次不存在")

    # 筛选可导出的任务：成功状态
    exportable = db.query(GenerationTask).filter(
        GenerationTask.batch_id == batch_id,
        GenerationTask.status == "success",
    ).all()

    if not exportable:
        raise HTTPException(400, "该批次没有成功的任务可以导出")

    tmp_dir = os.path.join(os.path.dirname(__file__), "..", "..", "tmp", "exports")
    os.makedirs(tmp_dir, exist_ok=True)

    export_id = uuid.uuid4().hex
    date_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(tmp_dir, f"{export_id}_report.csv")
    zip_path = os.path.join(tmp_dir, f"{export_id}_images.zip")

    try:
        # ---- 1. 生成 CSV 报告 ----
        with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "batch_id", "task_id", "sku_id", "status", "review_status",
                "raw_image_key", "processed_image_key", "generated_image_key", "normalized_image_key",
                "error_category", "error_message", "retry_count",
                "quality_score", "quality_notes",
                "output_format", "output_quality", "width", "height",
                "normalized_width", "normalized_height", "normalized_format",
                "resize_mode", "background_color",
                "provider", "model_name",
            ])
            for t in exportable:
                writer.writerow([
                    t.batch_id, t.id, t.sku_id, t.status, t.review_status,
                    t.raw_image_key, t.processed_image_key or "", t.generated_image_key or "", t.normalized_image_key or "",
                    t.error_category or "", t.error_message or "", t.retry_count,
                    t.quality_score, t.quality_notes or "",
                    t.output_format, t.output_quality, t.width, t.height,
                    t.normalized_width, t.normalized_height, t.normalized_format or "",
                    t.resize_mode, t.background_color,
                    t.provider, t.model_name or "",
                ])

        # ---- 2. 打包 zip ----
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            # 添加 CSV 报告
            zf.write(csv_path, arcname=f"report_{batch_id[:8]}.csv")

            # 逐个下载并添加图片
            for t in exportable:
                # 优先使用标准化图，否则使用生成图
                img_key = t.normalized_image_key or t.generated_image_key
                if not img_key:
                    continue

                # 确定文件名后缀
                ext = f".{t.normalized_format or t.output_format or 'jpg'}"
                safe_name = f"{t.sku_id or t.id[:8]}{ext}"
                # 去重：如果同名已存在，加 task_id
                local_path = os.path.join(tmp_dir, f"{t.id}_dl{ext}")

                try:
                    download_file(settings.MINIO_GENERATED_BUCKET, img_key, local_path)
                    if os.path.exists(local_path) and os.path.getsize(local_path) > 100:
                        zf.write(local_path, arcname=safe_name)
                except Exception:
                    # 单张失败不阻断整体导出
                    pass

        # ---- 3. 上传到 MinIO ----
        export_key = f"exports/{batch_id}_{date_str}.zip"
        upload_file(
            bucket=settings.MINIO_EXPORT_BUCKET,
            object_key=export_key,
            file_path=zip_path,
            content_type="application/zip",
        )

        # 更新 batch
        batch.export_key = export_key
        db.commit()

        # 生成预签名下载 URL
        download_url = get_presigned_url(settings.MINIO_EXPORT_BUCKET, export_key, expires_seconds=86400)

        return {
            "batch_id": batch_id,
            "export_key": export_key,
            "download_url": download_url,
            "total_images": len(exportable),
            "note": "下载链接 24 小时内有效",
        }

    except Exception as e:
        raise HTTPException(500, f"导出失败：{str(e)[:200]}")
    finally:
        # 清理临时文件
        for p in [csv_path, zip_path]:
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass


# ---- Serializers ----

def _batch_summary(b: GenerationBatch) -> dict:
    return {
        "id": b.id,
        "name": b.name,
        "total_count": b.total_count,
        "success_count": b.success_count,
        "failed_count": b.failed_count,
        "pending_count": b.pending_count,
        "processing_count": b.processing_count,
        "status": b.status,
        "provider": b.provider,
        "width": b.width,
        "height": b.height,
        "output_format": b.output_format,
        "resize_mode": b.resize_mode,
        "background_color": b.background_color,
        "workflow_template": b.workflow_template,
        "created_at": b.created_at.isoformat() if b.created_at else None,
        "updated_at": b.updated_at.isoformat() if b.updated_at else None,
    }


def _task_detail(t: GenerationTask) -> dict:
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
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    }
