"""
AI Provider 请求和响应的数据模型。
"""

from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class ImageGenerationRequest(BaseModel):
    """AI 生图请求，所有 Provider 统一使用此模型。"""
    task_id: str
    sku_id: Optional[str] = None
    input_image_path: str
    prompt: Optional[str] = None
    negative_prompt: Optional[str] = None
    width: int = 1200
    height: int = 1600
    output_format: str = "jpg"
    output_quality: int = 92
    resize_mode: str = "contain"
    background_color: str = "white"
    seed: Optional[int] = None
    workflow_template: Optional[str] = None
    workflow_version: Optional[str] = None
    model_name: Optional[str] = None
    provider_config: Optional[Dict[str, Any]] = None
    extra_params: Optional[Dict[str, Any]] = None


class ImageGenerationResult(BaseModel):
    """AI 生图结果，所有 Provider 统一返回此模型。"""
    success: bool
    provider: str
    provider_task_id: Optional[str] = None
    local_output_path: Optional[str] = None
    remote_output_url: Optional[str] = None
    raw_response: Optional[Dict[str, Any]] = None
    error_category: Optional[str] = None
    error_message: Optional[str] = None
    model_name: Optional[str] = None
    provider_version: Optional[str] = None
    output_width: Optional[int] = None
    output_height: Optional[int] = None
    output_format: Optional[str] = None


# Provider 错误统一分类
PROVIDER_ERROR_CATEGORIES = [
    "provider_offline",
    "provider_timeout",
    "provider_auth_error",
    "provider_rate_limited",
    "provider_quota_exceeded",
    "provider_invalid_request",
    "provider_generation_error",
    "provider_content_policy_error",
    "provider_unknown_error",
]
