"""
模特视频相关的 Pydantic schemas。
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class ModelVideoJobCreate(BaseModel):
    """创建模特视频任务请求"""
    input_asset_id: str = Field(..., description="输入图片资产 ID")
    title: str = Field(..., min_length=1, max_length=300, description="任务标题")
    model_template_id: str = Field(..., description="模特模板 ID")
    video_type: str = Field(..., description="视频类型")
    scene_style: Optional[str] = Field(None, max_length=1000, description="场景风格描述")
    motion_preset: str = Field(..., description="动作预设")
    duration_seconds: int = Field(5, ge=3, le=8, description="视频时长（秒）")
    aspect_ratio: str = Field("9:16", description="宽高比")
    width: int = Field(1080, ge=512, le=2048, description="输出宽度")
    height: int = Field(1920, ge=512, le=3072, description="输出高度")
    fps: int = Field(24, description="帧率")
    prompt: Optional[str] = Field(None, max_length=2000, description="自定义 prompt")
    negative_prompt: Optional[str] = Field(None, max_length=2000, description="负面 prompt")
    provider: str = Field("mock", description="Provider 名称")
    idempotency_key: Optional[str] = Field(None, description="幂等性 key")

    @field_validator("fps")
    @classmethod
    def validate_fps(cls, v):
        if v not in [16, 24, 30]:
            raise ValueError("fps 只允许 16、24、30")
        return v

    @field_validator("aspect_ratio")
    @classmethod
    def validate_aspect_ratio(cls, v):
        allowed = ["9:16", "1:1", "4:5", "16:9"]
        if v not in allowed:
            raise ValueError(f"aspect_ratio 只允许 {', '.join(allowed)}")
        return v


class ModelVideoJobResponse(BaseModel):
    """模特视频任务响应"""
    job_id: str
    status: str
    message: str


class ModelVideoJobListItem(BaseModel):
    """模特视频任务列表项"""
    job_id: str
    title: str
    status: str
    video_type: str
    motion_preset: str
    duration_seconds: int
    created_at: str
    finished_at: Optional[str] = None


class ModelVideoJobListResponse(BaseModel):
    """模特视频任务列表响应"""
    items: list[ModelVideoJobListItem]
    total: int


class ModelVideoResultDetail(BaseModel):
    """模特视频结果详情"""
    video_asset_id: str
    cover_asset_id: Optional[str] = None
    video_url: str
    cover_url: Optional[str] = None
    duration_seconds: float
    width: int
    height: int
    fps: int
    file_size: int


class ModelVideoJobDetail(BaseModel):
    """模特视频任务详情"""
    job_id: str
    status: str
    title: str
    video_type: str
    motion_preset: str
    input_asset: dict
    result: Optional[ModelVideoResultDetail] = None
    error_message: Optional[str] = None
    created_at: str
    finished_at: Optional[str] = None
