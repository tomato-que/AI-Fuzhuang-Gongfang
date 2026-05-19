"""
资源管理相关 Pydantic 模型。
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    object_key: str
    filename: str
    content_type: str
    size: int
    url: str


class AssetType:
    """资产类型常量"""
    RAW_IMAGE = "raw_image"
    GENERATED_IMAGE = "generated_image"
    RESTYLE_IMAGE = "restyle_image"
    VIDEO = "video"
    VIDEO_COVER = "video_cover"
    EXPORT_ZIP = "export_zip"


class AssetSource:
    """资产来源常量"""
    UPLOAD = "upload"
    BATCH_GENERATION = "batch_generation"
    RESTYLE = "restyle"
    MODEL_VIDEO = "model_video"
    EXPORT = "export"


class AssetResponse(BaseModel):
    """资产响应"""
    id: str
    asset_type: str
    filename: str
    content_type: str
    file_size: int
    width: Optional[int] = None
    height: Optional[int] = None
    duration_seconds: Optional[float] = None
    fps: Optional[int] = None
    source: str
    created_at: datetime
    preview_url: Optional[str] = None
    download_url: Optional[str] = None

    class Config:
        from_attributes = True


class AssetListResponse(BaseModel):
    """资产列表响应"""
    items: list[AssetResponse]
    total: int
    page: int = 1
    page_size: int = 20
