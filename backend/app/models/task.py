"""
生成任务表。
每条记录对应一张衣服图片的 AI 生成任务。
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Integer, Float, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GenerationTask(Base):
    __tablename__ = "generation_tasks"

    # --- 基础标识 ---
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("generation_batches.id"), nullable=False, index=True
    )
    sku_id: Mapped[str] = mapped_column(String(200), nullable=True)

    # --- 图片 Key ---
    raw_image_key: Mapped[str] = mapped_column(String(500), nullable=False)
    processed_image_key: Mapped[str] = mapped_column(String(500), nullable=True)
    generated_image_key: Mapped[str] = mapped_column(String(500), nullable=True)
    normalized_image_key: Mapped[str] = mapped_column(String(500), nullable=True)

    # --- Provider 信息 ---
    workflow_template: Mapped[str] = mapped_column(String(100), nullable=True)
    workflow_version: Mapped[str] = mapped_column(String(50), nullable=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=True)
    provider_version: Mapped[str] = mapped_column(String(50), nullable=True)
    provider_task_id: Mapped[str] = mapped_column(String(300), nullable=True)
    model_name: Mapped[str] = mapped_column(String(200), nullable=True)
    model_license_note: Mapped[str] = mapped_column(Text, nullable=True)

    # --- Prompt ---
    prompt: Mapped[str] = mapped_column(Text, nullable=True)
    negative_prompt: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 输出尺寸和格式 ---
    seed: Mapped[int] = mapped_column(Integer, nullable=True)
    width: Mapped[int] = mapped_column(Integer, nullable=True)
    height: Mapped[int] = mapped_column(Integer, nullable=True)
    output_format: Mapped[str] = mapped_column(String(10), nullable=True)
    output_quality: Mapped[int] = mapped_column(Integer, nullable=True)
    resize_mode: Mapped[str] = mapped_column(String(20), nullable=True)
    background_color: Mapped[str] = mapped_column(String(30), nullable=True)

    # 实际输出尺寸（标准化后）
    normalized_width: Mapped[int] = mapped_column(Integer, nullable=True)
    normalized_height: Mapped[int] = mapped_column(Integer, nullable=True)
    normalized_format: Mapped[str] = mapped_column(String(10), nullable=True)

    # --- 状态 ---
    # 任务状态: pending / processing / success / failed / retrying / cancelled
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)

    # 重试
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=2)

    # --- 错误信息 ---
    error_category: Mapped[str] = mapped_column(String(50), nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 质量检查 ---
    quality_score: Mapped[float] = mapped_column(Float, nullable=True)
    quality_notes: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 审核 ---
    # 审核状态: pending / approved / rejected / needs_retry / needs_manual_edit
    review_status: Mapped[str] = mapped_column(String(30), default="pending")
    review_notes: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 合规 ---
    commercial_use_checked: Mapped[bool] = mapped_column(Boolean, default=False)
    compliance_note: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 时间戳 ---
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<Task {self.id} sku={self.sku_id} status={self.status}>"
