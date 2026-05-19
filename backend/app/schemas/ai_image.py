"""
AI 图片生成请求和响应模型。
支持两种模式：
  - ai_generate：AI 生图（服装图 + 提示词生成）
  - image_to_image：图生图（商品图 + 效果参考图生成）
支持单张和多张批量上传。
"""

from __future__ import annotations

from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field


class GenerationMode(str, Enum):
    IMAGE_TO_IMAGE = "image_to_image"
    AI_GENERATE = "ai_generate"


# ---- 单张生成（保留向后兼容） ----

class AiImageGenerateResponse(BaseModel):
    success: bool
    task_id: str
    mode: str
    output_url: str
    output_width: int
    output_height: int
    output_format: str
    prompt_used: str
    error_message: Optional[str] = None


# ---- 批量生成 ----

class TaskResultItem(BaseModel):
    """批量生成中的单条结果。"""
    task_id: str
    success: bool
    sku_label: str = ""               # 商品标识（源文件名）
    output_url: str = ""
    output_width: int = 0
    output_height: int = 0
    output_format: str = ""
    error_message: Optional[str] = None


class BatchGenerateResponse(BaseModel):
    """批量生成响应。"""
    success: bool
    mode: str
    results: List[TaskResultItem] = []
    total: int = 0
    success_count: int = 0
    failed_count: int = 0
    prompt_used: str = ""
    zip_download_token: str = ""       # 用于下载 zip 的 token


# ---- 默认提示词 ----

DEFAULT_IMAGE_TO_IMAGE_PROMPT = (
    "请基于用户上传的参考效果图，生成一张高质量电商服装展示图。"
    "保持商品图的服装主体、颜色、版型、纹理和细节准确，不改变商品核心特征。"
    "参考效果图的风格、场景、光线和构图，"
    "画面干净、光线自然、构图适合电商平台展示，"
    "可用于商品主图或详情页。"
)

DEFAULT_AI_GENERATE_PROMPT = (
    "请根据用户上传的服装图片，生成一张高质量电商服装展示图。"
    "要求服装主体清晰，颜色、版型、材质、纹理和细节尽量保持与原图一致。"
    "生成适合电商平台使用的商品图，画面干净、光线柔和、构图专业，"
    "可搭配真实模特或简洁背景，整体风格高级、自然、具有商业质感。"
)
