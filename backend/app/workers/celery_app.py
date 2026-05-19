"""
Celery 应用配置。
启动 worker:
  cd backend && celery -A app.workers.celery_app worker --loglevel=info --pool=threads --concurrency=10
"""

from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "menswear_ai",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

# 自动发现任务
celery_app.autodiscover_tasks(["app.workers.tasks"])

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=4,
    worker_concurrency=10,
)
