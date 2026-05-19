"""
模特视频 Provider 基类。
"""

from typing import Optional
from pydantic import BaseModel


class VideoProviderRequest(BaseModel):
    """模特视频请求"""
    input_image_path: str
    model_template_id: str
    prompt: str
    negative_prompt: Optional[str] = None
    duration_seconds: int = 5
    width: int = 1080
    height: int = 1920
    fps: int = 24
    seed: Optional[int] = None
    workflow_template: Optional[str] = None
    node_config: Optional[dict] = None


class VideoProviderResult(BaseModel):
    """模特视频结果"""
    success: bool
    output_video_path: Optional[str] = None
    cover_image_path: Optional[str] = None
    provider_job_id: Optional[str] = None
    raw_metadata: Optional[dict] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class BaseVideoProvider:
    """模特视频 Provider 基类"""

    def __init__(self, config: dict):
        self.config = config

    def generate(self, request: VideoProviderRequest) -> VideoProviderResult:
        """
        生成模特视频。

        Args:
            request: 视频请求

        Returns:
            VideoProviderResult
        """
        raise NotImplementedError("Subclass must implement generate()")
