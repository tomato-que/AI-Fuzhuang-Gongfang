"""
智能改款任务表。

用户上传服装图片，选择改款方向，系统生成多张候选图。
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Integer, Float, DateTime, Text, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RestyleJob(Base):
    __tablename__ = "restyle_jobs"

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

    # --- 改款参数 ---
    garment_category: Mapped[str] = mapped_column(String(50), nullable=False)
    restyle_type: Mapped[str] = mapped_column(String(50), nullable=False)
    target_style: Mapped[str] = mapped_column(Text, nullable=True)
    target_color: Mapped[str] = mapped_column(String(100), nullable=True)
    fabric_description: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 保留/改变/避免元素 ---
    keep_elements: Mapped[str] = mapped_column(Text, nullable=True)  # JSON array
    change_elements: Mapped[str] = mapped_column(Text, nullable=True)  # JSON array
    avoid_elements: Mapped[str] = mapped_column(Text, nullable=True)  # JSON array

    # --- Prompt ---
    prompt: Mapped[str] = mapped_column(Text, nullable=True)
    negative_prompt: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 输出配置 ---
    output_count: Mapped[int] = mapped_column(Integer, default=4)
    width: Mapped[int] = mapped_column(Integer, default=1200)
    height: Mapped[int] = mapped_column(Integer, default=1600)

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
        Index("idx_restyle_user_status", "user_id", "status"),
        Index("idx_restyle_idempotency", "user_id", "idempotency_key", unique=True),
    )

    def __repr__(self) -> str:
        return f"<RestyleJob {self.id} user={self.user_id} status={self.status}>"


class RestyleResult(Base):
    __tablename__ = "restyle_results"

    # --- 基础标识 ---
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restyle_jobs.id"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    output_asset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assets.id"), nullable=False
    )

    # --- 结果信息 ---
    index: Mapped[int] = mapped_column(Integer, nullable=False)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="succeeded")

    # --- 质量评估 ---
    quality_note: Mapped[str] = mapped_column(Text, nullable=True)
    compliance_note: Mapped[str] = mapped_column(Text, nullable=True)

    # --- 时间戳 ---
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # --- 索引 ---
    __table_args__ = (
        Index("idx_restyle_result_job", "job_id", "index"),
    )

    def __repr__(self) -> str:
        return f"<RestyleResult {self.id} job={self.job_id} index={self.index}>"
