"""
生成批次表。
一次批量任务包含多个单张生成任务。
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Integer, DateTime, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class GenerationBatch(Base):
    __tablename__ = "generation_batches"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(300), nullable=False)

    # 数量统计
    total_count: Mapped[int] = mapped_column(Integer, default=0)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    pending_count: Mapped[int] = mapped_column(Integer, default=0)
    processing_count: Mapped[int] = mapped_column(Integer, default=0)

    # 状态：pending / processing / completed / partial_failed / failed / cancelled
    status: Mapped[str] = mapped_column(String(30), default="pending")

    # 输出配置（批次级，可被单任务覆盖）
    width: Mapped[int] = mapped_column(Integer, nullable=True)
    height: Mapped[int] = mapped_column(Integer, nullable=True)
    output_format: Mapped[str] = mapped_column(String(10), nullable=True)
    output_quality: Mapped[int] = mapped_column(Integer, nullable=True)
    resize_mode: Mapped[str] = mapped_column(String(20), nullable=True)
    background_color: Mapped[str] = mapped_column(String(30), nullable=True)

    # Provider 和 workflow
    workflow_template: Mapped[str] = mapped_column(String(100), nullable=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=True)

    # 导出
    export_key: Mapped[str] = mapped_column(String(500), nullable=True)

    # 幂等性
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=True, index=True)

    # 创建者（保留用于兼容，但主要使用 user_id）
    created_by: Mapped[str] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<Batch {self.name} status={self.status}>"
