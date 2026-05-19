"""
AI Provider 抽象基类。
所有 Provider 必须继承此类并实现 generate_image() 方法。
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult


class BaseImageProvider(ABC):
    """AI 图像生成 Provider 抽象基类。"""

    def __init__(self, provider_name: str, config: dict | None = None):
        self.provider_name = provider_name
        self.config = config or {}

    @abstractmethod
    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        """
        生成图片。
        - 成功：返回 ImageGenerationResult(success=True, local_output_path=...)
        - 失败：返回 ImageGenerationResult(success=False, error_category=..., error_message=...)
        """
        ...

    def get_info(self) -> dict:
        """返回 Provider 的基本信息，用于调试和监控。"""
        return {
            "provider": self.provider_name,
            "config_keys": list(self.config.keys()),
        }
