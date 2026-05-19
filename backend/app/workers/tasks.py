"""
Celery 异步任务。
包含核心的图片生成任务和批量任务编排。
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from celery import shared_task
from celery.exceptions import Retry as CeleryRetry
from sqlalchemy.orm import Session

from app.workers.celery_app import celery_app
from app.db.session import SessionLocal
from app.core.config import settings
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask
from app.schemas.provider import ImageGenerationRequest
from app.providers.provider_factory import create_provider
from app.services.image_preprocess_service import preprocess_image
from app.services.image_normalize_service import normalize_image
from app.services.image_quality_service import check_image_quality
from app.services.batch_stats_service import refresh_batch_stats
from app.utils.minio_client import upload_file, get_presigned_url, download_file


def _get_tmp_dir() -> str:
    d = os.path.join(os.path.dirname(__file__), "..", "..", "tmp", "celery_tasks")
    os.makedirs(d, exist_ok=True)
    return d


def _update_batch_counts(batch_id: str):
    """更新批次的统计计数。"""
    db: Session = SessionLocal()
    try:
        batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
        if not batch:
            return
        tasks = db.query(GenerationTask).filter(GenerationTask.batch_id == batch_id).all()
        batch.total_count = len(tasks)
        batch.success_count = sum(1 for t in tasks if t.status == "success")
        batch.failed_count = sum(1 for t in tasks if t.status == "failed")
        batch.pending_count = sum(1 for t in tasks if t.status == "pending")
        batch.processing_count = sum(1 for t in tasks if t.status == "processing")

        if batch.pending_count == 0 and batch.processing_count == 0:
            if batch.failed_count == 0:
                batch.status = "completed"
            elif batch.success_count == 0:
                batch.status = "failed"
            else:
                batch.status = "partial_failed"
        elif batch.processing_count > 0:
            batch.status = "processing"
        else:
            batch.status = "pending"

        batch.updated_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


@celery_app.task(bind=True, max_retries=2, default_retry_delay=30)
def generate_image_task(self, task_id: str):
    """
    异步生成图片任务。
    1. 查数据库获取 GenerationTask
    2. 预处理图片
    3. 调用 Provider
    4. 上传到 MinIO
    5. 更新数据库
    """
    db: Session = SessionLocal()
    task = None

    try:
        task = db.query(GenerationTask).filter(GenerationTask.id == task_id).first()
        if not task:
            return {"error": f"Task {task_id} not found"}

        # 更新状态为 processing
        task.status = "processing"
        task.started_at = datetime.now(timezone.utc)
        db.commit()
        refresh_batch_stats(task.batch_id)

        tmp_dir = _get_tmp_dir()

        # 1. 下载原图
        raw_local = os.path.join(tmp_dir, f"{task_id}_raw")
        os.makedirs(os.path.dirname(raw_local) if os.path.dirname(raw_local) else tmp_dir, exist_ok=True)
        download_file(settings.MINIO_RAW_BUCKET, task.raw_image_key, raw_local)

        # 2. 预处理
        pre_result = preprocess_image(raw_local, tmp_dir)
        if not pre_result.success:
            task.status = "failed"
            task.error_category = "preprocess_error"
            task.error_message = f"预处理失败：{pre_result.error_message}"
            task.finished_at = datetime.now(timezone.utc)
            db.commit()
            refresh_batch_stats(task.batch_id)
            return {"error": task.error_message}

        # 3. 上传预处理图
        processed_key = f"{task_id}_processed.png"
        upload_file(settings.MINIO_PROCESSED_BUCKET, processed_key, pre_result.output_path, "image/png")
        task.processed_image_key = processed_key

        # 4. 调用 Provider
        provider_name = task.provider or settings.DEFAULT_PROVIDER
        provider = create_provider(provider_name)

        gen_request = ImageGenerationRequest(
            task_id=task_id,
            sku_id=task.sku_id,
            input_image_path=pre_result.output_path,
            prompt=task.prompt,
            negative_prompt=task.negative_prompt,
            width=task.width or settings.DEFAULT_WIDTH,
            height=task.height or settings.DEFAULT_HEIGHT,
            output_format=task.output_format or settings.DEFAULT_OUTPUT_FORMAT,
            output_quality=task.output_quality or settings.DEFAULT_JPEG_QUALITY,
            resize_mode=task.resize_mode or settings.DEFAULT_RESIZE_MODE,
            background_color=task.background_color or settings.DEFAULT_BACKGROUND_COLOR,
            seed=task.seed,
            workflow_template=task.workflow_template,
            workflow_version=task.workflow_version,
            model_name=task.model_name,
        )

        gen_result = provider.generate_image(gen_request)

        if not gen_result.success:
            task.status = "failed"
            task.error_category = gen_result.error_category or "provider_generation_error"
            task.error_message = gen_result.error_message or "Provider 生成失败"
            task.finished_at = datetime.now(timezone.utc)
            task.provider_task_id = gen_result.provider_task_id
            db.commit()
            refresh_batch_stats(task.batch_id)
            if task.retry_count < task.max_retries:
                task.retry_count += 1
                task.status = "retrying"
                db.commit()
                countdown = 60 if gen_result.error_category == "provider_rate_limited" else 10
                raise self.retry(countdown=countdown)
            return {"error": task.error_message}

        # 5. 上传生成图
        gen_ext = f".{gen_result.output_format or task.output_format or 'jpg'}"
        gen_key = f"{task_id}_generated{gen_ext}"
        upload_file(
            settings.MINIO_GENERATED_BUCKET, gen_key,
            gen_result.local_output_path,
            f"image/{gen_result.output_format or 'jpg'}",
        )
        task.generated_image_key = gen_key
        task.provider_task_id = gen_result.provider_task_id
        task.model_name = gen_result.model_name
        task.provider_version = gen_result.provider_version

        # 5.5 标准化输出尺寸和格式
        norm_result = normalize_image(
            input_path=gen_result.local_output_path,
            output_dir=tmp_dir,
            target_width=task.width or settings.DEFAULT_WIDTH,
            target_height=task.height or settings.DEFAULT_HEIGHT,
            output_format=task.output_format or settings.DEFAULT_OUTPUT_FORMAT,
            output_quality=task.output_quality or settings.DEFAULT_JPEG_QUALITY,
            resize_mode=task.resize_mode or settings.DEFAULT_RESIZE_MODE,
            background_color=task.background_color or settings.DEFAULT_BACKGROUND_COLOR,
        )
        if norm_result.success:
            norm_ext = f".{norm_result.format}"
            norm_key = f"{task_id}_normalized{norm_ext}"
            upload_file(settings.MINIO_GENERATED_BUCKET, norm_key, norm_result.output_path,
                        f"image/{norm_result.format}")
            task.normalized_image_key = norm_key
            task.normalized_width = norm_result.width
            task.normalized_height = norm_result.height
            task.normalized_format = norm_result.format

        # 5.6 质量检查
        quality_path = norm_result.output_path if (norm_result.success and norm_result.output_path) else gen_result.local_output_path
        qr = check_image_quality(
            quality_path,
            expected_width=task.normalized_width or task.width,
            expected_height=task.normalized_height or task.height,
            expected_format=task.normalized_format or task.output_format,
        )
        task.quality_score = qr.score
        task.quality_notes = qr.notes

        # 6. 更新为成功
        task.status = "success"
        task.finished_at = datetime.now(timezone.utc)
        task.review_status = "pending"
        db.commit()
        refresh_batch_stats(task.batch_id)

        return {
            "task_id": task_id,
            "status": "success",
            "generated_image_key": gen_key,
        }

    except CeleryRetry:
        raise
    except self.MaxRetriesExceededError:
        if task:
            task.status = "failed"
            task.error_category = "max_retries_exceeded"
            task.error_message = "超过最大重试次数"
            task.finished_at = datetime.now(timezone.utc)
            db.commit()
            if task.batch_id:
                refresh_batch_stats(task.batch_id)
    except Exception as e:
        if task:
            task.status = "failed"
            task.error_category = "unknown_error"
            task.error_message = str(e)[:500]
            task.finished_at = datetime.now(timezone.utc)
            db.commit()
            if task.batch_id:
                refresh_batch_stats(task.batch_id)
        raise
    finally:
        db.close()


@celery_app.task
def process_batch_tasks(batch_id: str):
    """批次调度任务：将批次中所有 pending 任务逐个投递到队列。"""
    db: Session = SessionLocal()
    try:
        batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
        if not batch:
            return {"error": f"Batch {batch_id} not found"}

        batch.status = "processing"
        db.commit()

        tasks = db.query(GenerationTask).filter(
            GenerationTask.batch_id == batch_id,
            GenerationTask.status == "pending",
        ).all()

        for t in tasks:
            generate_image_task.delay(t.id)

        return {"batch_id": batch_id, "dispatched": len(tasks)}
    finally:
        db.close()


# ==================== 智能改款任务 ====================

@celery_app.task
def generate_restyle_job(job_id: str):
    """
    执行智能改款任务。

    流程：
    1. 查询任务
    2. 下载输入图片
    3. 调用 Provider 生成改款图片
    4. 上传结果到 MinIO
    5. 创建 Asset 和 RestyleResult 记录
    6. 更新任务状态
    """
    from app.models.restyle import RestyleJob, RestyleResult
    from app.models.asset import Asset
    from app.providers.restyle.provider_factory import create_restyle_provider
    from app.providers.restyle.base import RestyleProviderRequest
    from app.common.enums import TaskStatus, AssetType, AssetSource

    db: Session = SessionLocal()
    job = None

    try:
        # 1. 查询任务
        job = db.query(RestyleJob).filter(RestyleJob.id == job_id).first()
        if not job:
            return {"error": f"Job {job_id} not found"}

        # 更新状态为 processing
        job.status = TaskStatus.PROCESSING
        job.started_at = datetime.now(timezone.utc)
        db.commit()

        # 2. 查询输入资产
        input_asset = db.query(Asset).filter(Asset.id == job.input_asset_id).first()
        if not input_asset:
            raise Exception(f"Input asset {job.input_asset_id} not found")

        # 3. 下载输入图片到临时目录
        tmp_dir = _get_tmp_dir()
        input_filename = f"restyle_input_{job_id}.jpg"
        input_path = os.path.join(tmp_dir, input_filename)

        download_file(input_asset.bucket, input_asset.object_key, input_path)

        # 4. 构建 prompt
        prompt_parts = []
        if job.garment_category:
            prompt_parts.append(f"garment: {job.garment_category}")
        if job.restyle_type:
            prompt_parts.append(f"restyle_type: {job.restyle_type}")

        restyle_type = job.restyle_type or ''
        if job.target_color:
            prompt_parts.append(f"target color: {job.target_color}")
        if job.target_style:
            type_label_map = {
                'fabric': 'target fabric',
                'collar': 'target collar',
                'sleeve': 'target sleeve',
                'fit': 'target fit',
                'style': 'target style',
                'detail': 'target detail',
            }
            prefix = type_label_map.get(restyle_type, 'target style')
            prompt_parts.append(f"{prefix}: {job.target_style}")
        if job.fabric_description:
            prompt_parts.append(f"fabric: {job.fabric_description}")

        prompt = ", ".join(prompt_parts) if prompt_parts else "restyle menswear"

        # 5. 调用 Provider
        provider_name = getattr(job, 'provider', None) or settings.DEFAULT_RESTYLE_PROVIDER
        provider = create_restyle_provider(provider_name)
        request = RestyleProviderRequest(
            input_image_path=input_path,
            prompt=prompt,
            negative_prompt=job.negative_prompt,
            output_count=job.output_count,
            width=job.width,
            height=job.height,
            seed=job.seed
        )

        result = provider.generate(request)

        if not result.success:
            raise Exception(f"Provider error: {result.error_message}")

        # 6. 上传结果图片到 MinIO
        for idx, output_path in enumerate(result.output_paths):
            # 上传到 MinIO
            output_filename = f"restyle_{job_id}_{idx}.jpg"
            output_key = f"{settings.MINIO_GENERATED_BUCKET}/{output_filename}"

            upload_file(
                settings.MINIO_GENERATED_BUCKET,
                output_filename,
                output_path,
                "image/jpeg"
            )

            # 获取图片尺寸
            from PIL import Image
            with Image.open(output_path) as img:
                width, height = img.size

            file_size = os.path.getsize(output_path)

            # 创建 Asset 记录
            asset = Asset(
                user_id=job.user_id,
                asset_type=AssetType.RESTYLE_IMAGE,
                source=AssetSource.RESTYLE,
                bucket=settings.MINIO_GENERATED_BUCKET,
                object_key=output_filename,
                filename=output_filename,
                content_type="image/jpeg",
                file_size=file_size,
                width=width,
                height=height,
                related_task_id=job_id
            )
            db.add(asset)
            db.flush()

            # 创建 RestyleResult 记录
            restyle_result = RestyleResult(
                job_id=job_id,
                user_id=job.user_id,
                output_asset_id=asset.id,
                index=idx,
                width=width,
                height=height,
                status=TaskStatus.SUCCEEDED
            )
            db.add(restyle_result)

            # 清理临时文件
            if os.path.exists(output_path):
                os.remove(output_path)

        # 清理输入临时文件
        if os.path.exists(input_path):
            os.remove(input_path)

        # 7. 更新任务状态为成功
        job.status = TaskStatus.SUCCEEDED
        job.finished_at = datetime.now(timezone.utc)
        db.commit()

        return {
            "job_id": job_id,
            "status": "succeeded",
            "output_count": len(result.output_paths)
        }

    except Exception as e:
        if job:
            job.status = TaskStatus.FAILED
            job.error_code = "RESTYLE_ERROR"
            job.error_message = str(e)[:500]
            job.finished_at = datetime.now(timezone.utc)

            if job.retry_count < job.max_retries:
                job.retry_count += 1
                db.commit()
                generate_restyle_job.apply_async(args=[job_id], countdown=60)
            else:
                db.commit()

        raise
    finally:
        db.close()


# ==================== 模特视频任务 ====================

@celery_app.task
def generate_model_video_job(job_id: str):
    """
    执行模特视频任务。

    流程：
    1. 查询任务
    2. 下载输入图片
    3. 调用 Provider 生成视频和封面
    4. 上传结果到 MinIO
    5. 创建 Asset 和 ModelVideoResult 记录
    6. 更新任务状态
    """
    from app.models.model_video import ModelVideoJob, ModelVideoResult
    from app.models.asset import Asset
    from app.providers.video.provider_factory import create_video_provider
    from app.providers.video.base import VideoProviderRequest
    from app.common.enums import TaskStatus, AssetType, AssetSource

    db: Session = SessionLocal()
    job = None

    try:
        # 1. 查询任务
        job = db.query(ModelVideoJob).filter(ModelVideoJob.id == job_id).first()
        if not job:
            return {"error": f"Job {job_id} not found"}

        # 更新状态为 processing
        job.status = TaskStatus.PROCESSING
        job.started_at = datetime.now(timezone.utc)
        db.commit()

        # 2. 查询输入资产
        input_asset = db.query(Asset).filter(Asset.id == job.input_asset_id).first()
        if not input_asset:
            raise Exception(f"Input asset {job.input_asset_id} not found")

        # 3. 下载输入图片到临时目录
        tmp_dir = _get_tmp_dir()
        input_filename = f"video_input_{job_id}.jpg"
        input_path = os.path.join(tmp_dir, input_filename)

        download_file(input_asset.bucket, input_asset.object_key, input_path)

        # 4. 构建 prompt
        prompt = job.prompt or f"professional male model wearing menswear, {job.motion_preset}, {job.scene_style or 'clean studio'}"

        # 5. 调用 Provider
        provider_name = getattr(job, 'provider', None) or settings.DEFAULT_VIDEO_PROVIDER
        provider = create_video_provider(provider_name)
        request = VideoProviderRequest(
            input_image_path=input_path,
            model_template_id=job.model_template_id,
            prompt=prompt,
            negative_prompt=job.negative_prompt,
            duration_seconds=job.duration_seconds,
            width=job.width,
            height=job.height,
            fps=job.fps,
            seed=job.seed
        )

        result = provider.generate(request)

        if not result.success:
            raise Exception(f"Provider error: {result.error_message}")

        # 6. 上传视频到 MinIO
        video_filename = f"video_{job_id}.mp4"
        upload_file(
            settings.MINIO_GENERATED_BUCKET,
            video_filename,
            result.output_video_path,
            "video/mp4"
        )

        video_file_size = os.path.getsize(result.output_video_path)

        # 创建视频 Asset
        video_asset = Asset(
            user_id=job.user_id,
            asset_type=AssetType.VIDEO,
            source=AssetSource.MODEL_VIDEO,
            bucket=settings.MINIO_GENERATED_BUCKET,
            object_key=video_filename,
            filename=video_filename,
            content_type="video/mp4",
            file_size=video_file_size,
            width=job.width,
            height=job.height,
            duration_seconds=float(job.duration_seconds),
            fps=job.fps,
            related_task_id=job_id
        )
        db.add(video_asset)
        db.flush()

        # 7. 上传封面到 MinIO
        cover_asset_id = None
        if result.cover_image_path:
            cover_filename = f"cover_{job_id}.jpg"
            upload_file(
                settings.MINIO_GENERATED_BUCKET,
                cover_filename,
                result.cover_image_path,
                "image/jpeg"
            )

            from PIL import Image
            with Image.open(result.cover_image_path) as img:
                cover_width, cover_height = img.size

            cover_file_size = os.path.getsize(result.cover_image_path)

            # 创建封面 Asset
            cover_asset = Asset(
                user_id=job.user_id,
                asset_type=AssetType.VIDEO_COVER,
                source=AssetSource.MODEL_VIDEO,
                bucket=settings.MINIO_GENERATED_BUCKET,
                object_key=cover_filename,
                filename=cover_filename,
                content_type="image/jpeg",
                file_size=cover_file_size,
                width=cover_width,
                height=cover_height,
                related_task_id=job_id
            )
            db.add(cover_asset)
            db.flush()
            cover_asset_id = cover_asset.id

        # 8. 创建 ModelVideoResult 记录
        video_result = ModelVideoResult(
            job_id=job_id,
            user_id=job.user_id,
            video_asset_id=video_asset.id,
            cover_asset_id=cover_asset_id,
            duration_seconds=float(job.duration_seconds),
            width=job.width,
            height=job.height,
            fps=job.fps,
            file_size=video_file_size,
            status=TaskStatus.SUCCEEDED
        )
        db.add(video_result)

        # 清理临时文件
        if os.path.exists(input_path):
            os.remove(input_path)
        if os.path.exists(result.output_video_path):
            os.remove(result.output_video_path)
        if result.cover_image_path and os.path.exists(result.cover_image_path):
            os.remove(result.cover_image_path)

        # 9. 更新任务状态为成功
        job.status = TaskStatus.SUCCEEDED
        job.finished_at = datetime.now(timezone.utc)
        db.commit()

        return {
            "job_id": job_id,
            "status": "succeeded",
            "video_asset_id": video_asset.id
        }

    except Exception as e:
        if job:
            job.status = TaskStatus.FAILED
            job.error_code = "VIDEO_ERROR"
            job.error_message = str(e)[:500]
            job.finished_at = datetime.now(timezone.utc)

            if job.retry_count < job.max_retries:
                job.retry_count += 1
                db.commit()
                generate_model_video_job.apply_async(args=[job_id], countdown=60)
            else:
                db.commit()

        raise
    finally:
        db.close()

