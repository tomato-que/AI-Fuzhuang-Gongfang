"""
Provider 配置表。
记录每个 AI Provider 的非敏感配置摘要。
注意：API Key 不存数据库，只从 .env 读取。
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Boolean, DateTime, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProviderConfig(Base):
    __tablename__ = "provider_configs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    provider: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    default_model_name: Mapped[str] = mapped_column(String(200), nullable=True)
    base_url: Mapped[str] = mapped_column(String(500), nullable=True)

    # 商用授权
    commercial_use_checked: Mapped[bool] = mapped_column(Boolean, default=False)
    license_note: Mapped[str] = mapped_column(Text, nullable=True)

    # 非敏感的扩展配置（JSON）
    config_json: Mapped[dict] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<ProviderConfig {self.provider} enabled={self.is_enabled}>"
