"""
批次统计更新服务。
每次任务状态变化后调用，统一更新批次的计数和状态。
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask


def refresh_batch_stats(batch_id: str):
    """重新计算并更新批次统计数据。"""
    db: Session = SessionLocal()
    try:
        batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
        if not batch:
            return

        tasks = db.query(GenerationTask).filter(
            GenerationTask.batch_id == batch_id
        ).all()

        total = len(tasks)
        if total == 0:
            batch.total_count = 0
            batch.success_count = 0
            batch.failed_count = 0
            batch.pending_count = 0
            batch.processing_count = 0
            batch.status = "empty"
            batch.updated_at = datetime.now(timezone.utc)
            db.commit()
            return

        success_count = sum(1 for t in tasks if t.status == "success")
        failed_count = sum(1 for t in tasks if t.status == "failed")
        pending_count = sum(1 for t in tasks if t.status == "pending")
        processing_count = sum(1 for t in tasks if t.status in ("processing", "retrying"))

        batch.total_count = total
        batch.success_count = success_count
        batch.failed_count = failed_count
        batch.pending_count = pending_count
        batch.processing_count = processing_count

        # batch 整体状态
        if processing_count > 0:
            batch.status = "processing"
        elif pending_count == total:
            batch.status = "pending"
        elif failed_count == total:
            batch.status = "failed"
        elif success_count == total:
            batch.status = "completed"
        elif success_count > 0 and failed_count > 0:
            batch.status = "partial_failed"
        else:
            batch.status = "pending"

        batch.updated_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()
