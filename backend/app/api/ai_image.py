"""
AI 图片生成接口（异步 Celery 版）。
- POST /generate              单张生成
- POST /generate-batch        批量生成（异步分发到 Celery）
- GET  /batches/{batch_id}    轮询批次进度
- GET  /tasks/{task_id}       轮询单任务状态
- POST /batches/{batch_id}/retry-failed  重试失败任务
- POST /download-zip          批量 zip 下载
"""

from __future__ import annotations

import os
import io
import uuid
import zipfile
from pathlib import Path
from typing import List
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.config import settings
from app.db.session import get_db
from app.api.deps import require_operator_or_admin, optional_user
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask
from app.schemas.ai_image import (
    AiImageGenerateResponse,
    BatchGenerateResponse,
    TaskResultItem,
    DEFAULT_IMAGE_TO_IMAGE_PROMPT,
    DEFAULT_AI_GENERATE_PROMPT,
)
from app.workers.tasks import generate_image_task, process_batch_tasks
from app.utils.minio_client import upload_file, get_presigned_url, download_file

router = APIRouter(prefix="/api/ai-image", tags=["ai-image"])

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

_zip_cache: dict[str, list[tuple[str, str, str]]] = {}


def _tmp_dir() -> str:
    d = os.path.join(os.path.dirname(__file__), "..", "..", "tmp", "ai_generate")
    os.makedirs(d, exist_ok=True)
    return d


def _validate_file(file: UploadFile):
    if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(400, f"不支持格式：{file.content_type}。仅 jpg/png/webp")
    ext = Path(file.filename or "x.jpg").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"不支持后缀：{ext}。仅 jpg/png/webp")


def _resolve_prompt(mode: str, user_prompt: str, use_default: bool) -> str:
    default = DEFAULT_IMAGE_TO_IMAGE_PROMPT if mode == "image_to_image" else DEFAULT_AI_GENERATE_PROMPT
    if use_default:
        return default
    if user_prompt and user_prompt.strip():
        return user_prompt.strip()
    return default


# ==================== 单张生成 ====================

@router.post("/generate", response_model=AiImageGenerateResponse)
async def generate_single(
    mode: str = Form(default="ai_generate"),
    file: UploadFile = File(...),
    prompt: str = Form(default=""),
    use_default_prompt: bool = Form(default=False),
    width: int = Form(default=1200),
    height: int = Form(default=1600),
    output_format: str = Form(default="jpg"),
    db: Session = Depends(get_db),
    current_user=Depends(optional_user),
):
    """单张图片生成。需要登录。"""
    if not current_user:
        raise HTTPException(401, "请先登录后使用 AI 生图功能")
    if mode not in ("ai_generate", "image_to_image"):
        raise HTTPException(400, f"不支持的模式：{mode}")
    _validate_file(file)

    task_id = uuid.uuid4().hex
    batch_id = uuid.uuid4().hex
    ext = Path(file.filename or "img.jpg").suffix.lower()
    raw_key = f"{task_id}_raw{ext}"

    # 保存到临时文件 + 上传 MinIO
    tmp_path = os.path.join(_tmp_dir(), raw_key)
    contents = await file.read()
    with open(tmp_path, "wb") as f:
        f.write(contents)

    try:
        upload_file(settings.MINIO_RAW_BUCKET, raw_key, tmp_path,
                    file.content_type or "application/octet-stream")
    except Exception as e:
        raise HTTPException(500, f"文件上传失败（MinIO）: {str(e)[:200]}")

    final_prompt = _resolve_prompt(mode, prompt, use_default_prompt)

    # 创建 DB 记录
    batch = GenerationBatch(
        id=batch_id, name=f"single_{task_id[:8]}",
        user_id=current_user.id,
        total_count=1, status="pending",
        width=width, height=height, output_format=output_format,
        provider=settings.DEFAULT_PROVIDER,
        created_by=current_user.username,
    )
    db.add(batch)
    task = GenerationTask(
        id=task_id, batch_id=batch_id,
        user_id=current_user.id,
        sku_id=Path(file.filename or "img").stem,
        raw_image_key=raw_key, prompt=final_prompt,
        width=width, height=height,
        output_format=output_format, output_quality=settings.DEFAULT_JPEG_QUALITY,
        resize_mode=settings.DEFAULT_RESIZE_MODE,
        background_color=settings.DEFAULT_BACKGROUND_COLOR,
        provider=settings.DEFAULT_PROVIDER,
        status="pending",
    )
    db.add(task)
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(500, f"数据库写入失败: {str(e)[:200]}")

    # 异步投递到 Celery
    generate_image_task.delay(task_id)

    return AiImageGenerateResponse(
        success=True, task_id=task_id, mode=mode,
        output_url=f"/api/ai-image/tasks/{task_id}",
        output_width=width, output_height=height,
        output_format=output_format, prompt_used=final_prompt,
    )


# ==================== 批量生成 ====================

@router.post("/generate-batch", response_model=BatchGenerateResponse)
async def generate_batch(
    mode: str = Form(default="ai_generate"),
    files: List[UploadFile] = File(default_factory=list),
    product_files: List[UploadFile] = File(default_factory=list),
    reference_files: List[UploadFile] = File(default_factory=list),
    prompt: str = Form(default=""),
    use_default_prompt: bool = Form(default=False),
    width: int = Form(default=1200),
    height: int = Form(default=1600),
    output_format: str = Form(default="jpg"),
    db: Session = Depends(get_db),
    current_user=Depends(optional_user),
):
    """批量图片生成（异步 Celery）。免登录可用。"""
    if mode not in ("ai_generate", "image_to_image"):
        raise HTTPException(400, f"不支持的模式：{mode}")

    # 校验所有文件
    all_files = []
    if mode == "ai_generate":
        if not files:
            raise HTTPException(400, "AI生图：请至少上传一张图片")
        for f in files:
            _validate_file(f)
            all_files = [(f, Path(f.filename or "img").stem, None) for f in files]
    else:
        if not product_files:
            raise HTTPException(400, "图生图：请至少上传一张商品图")
        if not reference_files:
            raise HTTPException(400, "图生图：请至少上传一张效果参考图")
        for f in product_files:
            _validate_file(f)
        for f in reference_files:
            _validate_file(f)
        for pf in product_files:
            p_label = Path(pf.filename or "product").stem
            for rf in reference_files:
                r_label = Path(rf.filename or "ref").stem
                all_files.append((pf, f"{p_label}_{r_label}", rf))

    final_prompt = _resolve_prompt(mode, prompt, use_default_prompt)
    batch_id = uuid.uuid4().hex
    results: list[TaskResultItem] = []

    # 创建批次
    batch = GenerationBatch(
        id=batch_id,
        name=f"batch_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
        user_id=current_user.id if current_user else None,
        total_count=len(all_files), pending_count=len(all_files),
        status="pending",
        width=width, height=height, output_format=output_format,
        provider=settings.DEFAULT_PROVIDER,
        workflow_template="menswear_basic" if mode == "image_to_image" else None,
        created_by=current_user.username if current_user else "anonymous",
    )
    db.add(batch)

    # 创建任务 + 上传原图
    for main_file, label, ref_file in all_files:
        task_id = uuid.uuid4().hex
        ext = Path(main_file.filename or "img.jpg").suffix.lower()

        # 保存并上传原图
        raw_key = f"{task_id}_raw{ext}"
        tmp_path = os.path.join(_tmp_dir(), raw_key)
        main_file.file.seek(0)
        with open(tmp_path, "wb") as f:
            f.write(main_file.file.read())
        upload_file(settings.MINIO_RAW_BUCKET, raw_key, tmp_path,
                    main_file.content_type or "application/octet-stream")

        task = GenerationTask(
            id=task_id, batch_id=batch_id,
            user_id=current_user.id if current_user else None,
            sku_id=label,
            raw_image_key=raw_key,
            prompt=final_prompt,
            width=width, height=height,
            output_format=output_format,
            output_quality=settings.DEFAULT_JPEG_QUALITY,
            resize_mode=settings.DEFAULT_RESIZE_MODE,
            background_color=settings.DEFAULT_BACKGROUND_COLOR,
            provider=settings.DEFAULT_PROVIDER,
            status="pending",
        )
        db.add(task)
        results.append(TaskResultItem(
            task_id=task_id, success=False, sku_label=label,
            output_width=width, output_height=height, output_format=output_format,
        ))

    db.commit()

    # 异步分发到 Celery
    process_batch_tasks.delay(batch_id)

    return BatchGenerateResponse(
        success=True, mode=mode,
        results=results, total=len(results),
        success_count=0, failed_count=0,
        prompt_used=final_prompt,
        zip_download_token=batch_id,  # 用 batch_id 做 token
    )


# ==================== 轮询接口 ====================

@router.get("/batches/{batch_id}")
def get_batch_status(batch_id: str, db: Session = Depends(get_db),
                     _user=Depends(require_operator_or_admin)):
    """查询批次进度。前端每 2-3 秒轮询一次。"""
    batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(404, "批次不存在")

    tasks = db.query(GenerationTask).filter(
        GenerationTask.batch_id == batch_id
    ).order_by(GenerationTask.created_at).all()

    items = []
    for t in tasks:
        url = ""
        if t.generated_image_key:
            url = get_presigned_url(settings.MINIO_GENERATED_BUCKET, t.generated_image_key)
        items.append({
            "task_id": t.id,
            "sku_label": t.sku_id or "",
            "status": t.status,
            "error_message": t.error_message or "",
            "output_url": url,
            "output_width": t.normalized_width or t.width or 0,
            "output_height": t.normalized_height or t.height or 0,
            "output_format": t.normalized_format or t.output_format or "",
        })

    return {
        "batch_id": batch.id,
        "name": batch.name,
        "status": batch.status,
        "total": batch.total_count,
        "success_count": batch.success_count,
        "failed_count": batch.failed_count,
        "pending_count": batch.pending_count,
        "processing_count": batch.processing_count,
        "provider": batch.provider,
        "tasks": items,
    }


@router.get("/tasks/{task_id}")
def get_task_status(task_id: str, db: Session = Depends(get_db),
                    _user=Depends(require_operator_or_admin)):
    """查询单个任务状态。"""
    t = db.query(GenerationTask).filter(GenerationTask.id == task_id).first()
    if not t:
        raise HTTPException(404, "任务不存在")

    url = ""
    if t.generated_image_key:
        url = get_presigned_url(settings.MINIO_GENERATED_BUCKET, t.generated_image_key)

    return {
        "task_id": t.id,
        "batch_id": t.batch_id,
        "sku_label": t.sku_id or "",
        "status": t.status,
        "review_status": t.review_status,
        "error_category": t.error_category or "",
        "error_message": t.error_message or "",
        "output_url": url,
        "output_width": t.normalized_width or t.width or 0,
        "output_height": t.normalized_height or t.height or 0,
        "output_format": t.normalized_format or t.output_format or "",
        "retry_count": t.retry_count,
        "prompt_used": t.prompt or "",
    }


@router.get("/tasks/{task_id}/status")
def get_task_status_public(task_id: str, db: Session = Depends(get_db)):
    """公开的任务状态查询（用于前端轮询）。"""
    t = db.query(GenerationTask).filter(GenerationTask.id == task_id).first()
    if not t:
        raise HTTPException(404, "任务不存在")

    url = ""
    if t.status == "success" and t.generated_image_key:
        url = get_presigned_url(settings.MINIO_GENERATED_BUCKET, t.generated_image_key)

    return {
        "success": True,
        "data": {
            "task_id": t.id,
            "status": t.status,
            "output_url": url,
            "output_width": t.normalized_width or t.width or 0,
            "output_height": t.normalized_height or t.height or 0,
            "output_format": t.normalized_format or t.output_format or "",
            "error_message": t.error_message or "",
        }
    }


@router.post("/batches/{batch_id}/retry-failed")
def retry_failed_tasks(batch_id: str, db: Session = Depends(get_db),
                       _user=Depends(require_operator_or_admin)):
    """重试批次中所有失败的任务。"""
    batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(404, "批次不存在")

    failed = db.query(GenerationTask).filter(
        GenerationTask.batch_id == batch_id,
        GenerationTask.status == "failed",
    ).all()

    for t in failed:
        t.status = "pending"
        t.error_category = None
        t.error_message = None
        generate_image_task.delay(t.id)

    batch.pending_count += len(failed)
    batch.failed_count = max(0, batch.failed_count - len(failed))
    batch.status = "processing"
    db.commit()

    return {"retried": len(failed)}


@router.get("/batches")
def list_batches(
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0),
    db: Session = Depends(get_db),
    _user=Depends(require_operator_or_admin),
):
    """列出所有批次。"""
    total = db.query(GenerationBatch).count()
    batches = db.query(GenerationBatch).order_by(
        desc(GenerationBatch.created_at)
    ).offset(offset).limit(limit).all()

    return {
        "total": total,
        "items": [{
            "batch_id": b.id,
            "name": b.name,
            "status": b.status,
            "total": b.total_count,
            "success_count": b.success_count,
            "failed_count": b.failed_count,
            "processing_count": b.processing_count,
            "provider": b.provider,
            "created_at": b.created_at.isoformat() if b.created_at else "",
        } for b in batches],
    }


# ==================== Zip 下载 ====================

@router.post("/download-zip")
async def download_zip(
    zip_token: str = Form(...),
    db: Session = Depends(get_db),
    _current_user=Depends(require_operator_or_admin),
):
    """下载批次所有成功图的 zip 压缩包（zip_token = batch_id）。"""
    batch = db.query(GenerationBatch).filter(GenerationBatch.id == zip_token).first()
    if not batch:
        raise HTTPException(400, "批次不存在或 token 无效")

    tasks = db.query(GenerationTask).filter(
        GenerationTask.batch_id == zip_token,
        GenerationTask.status == "success",
    ).all()

    if not tasks:
        raise HTTPException(400, "该批次没有成功的任务")

    tmp_dir = _tmp_dir()
    zip_buf = io.BytesIO()
    downloaded_files = []

    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for t in tasks:
            if not t.generated_image_key:
                continue
            ext = f".{t.output_format or 'jpg'}"
            local = os.path.join(tmp_dir, f"{t.id}_dl{ext}")
            try:
                download_file(settings.MINIO_GENERATED_BUCKET, t.generated_image_key, local)
                zf.write(local, arcname=f"{t.sku_id or t.id[:8]}{ext}")
                downloaded_files.append(local)
            except Exception:
                pass

    for f in downloaded_files:
        try:
            os.remove(f)
        except OSError:
            pass

    zip_buf.seek(0)
    return StreamingResponse(
        zip_buf, media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename=batch_{zip_token[:8]}.zip"},
    )
