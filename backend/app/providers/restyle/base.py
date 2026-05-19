"""
智能改款 Provider 基类。
"""

from typing import List, Optional
from pydantic import BaseModel


class RestyleProviderRequest(BaseModel):
    """智能改款请求"""
    input_image_path: str
    prompt: str
    negative_prompt: Optional[str] = None
    output_count: int = 4
    width: int = 1200
    height: int = 1600
    seed: Optional[int] = None
    workflow_template: Optional[str] = None
    node_config: Optional[dict] = None


class RestyleProviderResult(BaseModel):
    """智能改款结果"""
    success: bool
    output_paths: List[str] = []
    provider_job_id: Optional[str] = None
    raw_metadata: Optional[dict] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None


class BaseRestyleProvider:
    """智能改款 Provider 基类"""

    def __init__(self, config: dict):
        self.config = config

    def generate(self, request: RestyleProviderRequest) -> RestyleProviderResult:
        """
        生成智能改款图片。

        Args:
            request: 改款请求

        Returns:
            RestyleProviderResult
        """
        raise NotImplementedError("Subclass must implement generate()")
