"""
智能改款相关的 Pydantic schemas。
"""

from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class RestyleJobCreate(BaseModel):
    """创建智能改款任务请求"""
    input_asset_id: str = Field(..., description="输入图片资产 ID")
    title: str = Field(..., min_length=1, max_length=300, description="任务标题")
    garment_category: str = Field(..., description="服装类别")
    restyle_type: str = Field(..., description="改款类型")
    target_style: Optional[str] = Field(None, max_length=1000, description="目标风格描述")
    target_color: Optional[str] = Field(None, max_length=100, description="目标颜色")
    fabric_description: Optional[str] = Field(None, max_length=1000, description="面料描述")
    keep_elements: Optional[List[str]] = Field(None, description="保留元素列表")
    change_elements: Optional[List[str]] = Field(None, description="改变元素列表")
    avoid_elements: Optional[List[str]] = Field(None, description="避免元素列表")
    output_count: int = Field(4, ge=1, le=6, description="输出图片数量")
    width: int = Field(1200, ge=512, le=2048, description="输出宽度")
    height: int = Field(1600, ge=512, le=3072, description="输出高度")
    provider: str = Field("mock", description="Provider 名称")
    idempotency_key: Optional[str] = Field(None, description="幂等性 key")

    @field_validator("keep_elements", "change_elements", "avoid_elements")
    @classmethod
    def validate_elements(cls, v):
        if v is not None and len(v) > 10:
            raise ValueError("元素列表最多 10 项")
        if v is not None:
            for item in v:
                if len(item) > 200:
                    raise ValueError("单个元素描述最多 200 字符")
        return v


class RestyleJobResponse(BaseModel):
    """智能改款任务响应"""
    job_id: str
    status: str
    message: str


class RestyleJobListItem(BaseModel):
    """智能改款任务列表项"""
    job_id: str
    title: str
    status: str
    garment_category: str
    restyle_type: str
    output_count: int
    created_at: str
    finished_at: Optional[str] = None


class RestyleJobListResponse(BaseModel):
    """智能改款任务列表响应"""
    items: List[RestyleJobListItem]
    total: int


class RestyleResultItem(BaseModel):
    """智能改款结果项"""
    result_id: str
    asset_id: str
    preview_url: str
    download_url: str
    width: int
    height: int
    quality_note: Optional[str] = None


class RestyleJobDetail(BaseModel):
    """智能改款任务详情"""
    job_id: str
    status: str
    title: str
    garment_category: str
    restyle_type: str
    input_asset: dict
    results: List[RestyleResultItem]
    error_message: Optional[str] = None
    created_at: str
    finished_at: Optional[str] = None
