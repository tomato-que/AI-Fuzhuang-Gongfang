"""
资产表：统一管理所有图片、视频等文件资产。

asset_type 枚举：
- raw_image: 用户上传的原始图片
- generated_image: AI 生成的图片
- restyle_image: 智能改款生成的图片
- video: 模特视频
- video_cover: 视频封面图
- export_zip: 导出的 zip 文件

source 枚举：
- upload: 用户上传
- batch_generation: 批量生成
- restyle: 智能改款
- model_video: 模特视频
- export: 导出
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Integer, Float, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )

    # 资产类型
    asset_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    # MinIO 存储信息
    bucket: Mapped[str] = mapped_column(String(100), nullable=False)
    object_key: Mapped[str] = mapped_column(String(500), nullable=False, unique=True, index=True)

    # 文件信息
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)

    # 图片/视频元数据
    width: Mapped[int] = mapped_column(Integer, nullable=True)
    height: Mapped[int] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=True)
    fps: Mapped[int] = mapped_column(Integer, nullable=True)

    # 文件校验
    checksum: Mapped[str] = mapped_column(String(64), nullable=True)

    # 来源
    source: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    # 关联任务（可选）
    related_batch_id: Mapped[str] = mapped_column(String(36), nullable=True, index=True)
    related_task_id: Mapped[str] = mapped_column(String(36), nullable=True, index=True)

    # 软删除
    is_deleted: Mapped[bool] = mapped_column(default=False, index=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<Asset {self.id} type={self.asset_type} user={self.user_id}>"
