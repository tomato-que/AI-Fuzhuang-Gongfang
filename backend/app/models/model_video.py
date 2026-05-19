"""
模特视频任务表。

用户上传服装图片，选择模特模板和动作场景，系统生成短视频。
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Integer, Float, DateTime, Text, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ModelVideoJob(Base):
    __tablename__ = "model_video_jobs"

    # --- 基础标识 ---
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    input_asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id"), nullable=False
    )

    # --- 任务信息 ---
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="queued", index=True)

    # --- 视频参数 ---
    model_template_id: Mapped[str] = mapped_column(String(100), nullable=False)
    video_type: Mapped[str] = mapped_column(String(50), nullable=False)
    scene_style: Mapped[str] = mapped_column(Text, nullable=True)
    motion_preset: Mapped[str] = mapped_column(String(50), nullable=False)

    # --- 输出配置 ---
    duration_seconds: Mapped[int] = mapped_column(Integer, default=5)
    aspect_ratio: Mapped[str] = mapped_column(String(10), default="9:16")
    width: Mapped[int] = mapped_column(Integer, default=1080)
    height: Mapped[int] = mapped_column(Integer, default=1920)
    fps: Mapped[int] = mapped_column(Integer, default=24)

    # --- Prompt ---
    prompt: Mapped[str] = mapped_column(Text, nullable=True)
    negative_prompt: Mapped[str] = mapped_column(Text, nullable=True)

    # --- Provider 信息 ---
    provider: Mapped[str] = mapped_column(String(50), default="mock")
    workflow_template: Mapped[str] = mapped_column(String(100), nullable=True)
    workflow_version: Mapped[str] = mapped_column(String(50), nullable=True)
    seed: Mapped[int] = mapped_column(Integer, nullable=True)

    # --- 重试控制 ---
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=2)

    # --- 错误信息 ---
    error_code: Mapped[str] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 幂等性 ---
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=True, index=True)

    # --- 时间戳 ---
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)

    # --- 索引 ---
    __table_args__ = (
        Index("idx_video_user_status", "user_id", "status"),
        Index("idx_video_idempotency", "user_id", "idempotency_key", unique=True),
    )

    def __repr__(self) -> str:
        return f"<ModelVideoJob {self.id} user={self.user_id} status={self.status}>"


class ModelVideoResult(Base):
    __tablename__ = "model_video_results"

    # --- 基础标识 ---
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("model_video_jobs.id"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    video_asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id"), nullable=False
    )
    cover_asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id"), nullable=True
    )

    # --- 视频信息 ---
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    fps: Mapped[int] = mapped_column(Integer, nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="succeeded")

    # --- 质量评估 ---
    quality_note: Mapped[str] = mapped_column(Text, nullable=True)
    compliance_note: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 时间戳 ---
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    def __repr__(self) -> str:
        return f"<ModelVideoResult {self.id} job={self.job_id}>"
