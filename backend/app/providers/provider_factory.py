"""
Provider 工厂。
根据 provider 名称创建对应的 Provider 实例。
"""

from __future__ import annotations

from app.providers.base import BaseImageProvider


# Provider 名称到类的注册表
_PROVIDER_REGISTRY: dict[str, type[BaseImageProvider]] = {}


def register_provider(name: str, cls: type[BaseImageProvider]):
    """将 Provider 类注册到工厂。"""
    _PROVIDER_REGISTRY[name] = cls


def create_provider(provider_name: str, config: dict | None = None) -> BaseImageProvider:
    """
    根据名称创建 Provider 实例。

    可用的 Provider 名称：
      - mock          -> MockProvider（本地测试）
      - comfyui       -> ComfyUIProvider（本地 ComfyUI）
      - openai_image  -> OpenAIImageProvider（预留）
      - gemini_image  -> GeminiImageProvider（预留）
      - jimeng        -> JimengProvider（预留）
      - kling         -> KlingProvider（预留）
    """
    cls = _PROVIDER_REGISTRY.get(provider_name)
    if cls is None:
        raise ValueError(
            f"未知的 Provider: {provider_name}。"
            f"可用的 Provider: {list(_PROVIDER_REGISTRY.keys())}"
        )
    return cls(config=config)


def get_available_providers() -> list[str]:
    """返回所有已注册的 Provider 名称。"""
    return list(_PROVIDER_REGISTRY.keys())


# --- 注册所有 Provider ---
# 在模块加载时自动注册，确保 import 后就可使用

from app.providers.mock_provider import MockProvider
from app.providers.comfyui_provider import ComfyUIProvider
from app.providers.openai_image_provider import OpenAIImageProvider
from app.providers.gemini_image_provider import GeminiImageProvider
from app.providers.jimeng_provider import JimengProvider
from app.providers.kling_provider import KlingProvider
from app.providers.stability_provider import StabilityProvider
from app.providers.replicate_provider import ReplicateProvider

register_provider("mock", MockProvider)
register_provider("comfyui", ComfyUIProvider)
register_provider("openai_image", OpenAIImageProvider)
register_provider("gemini_image", GeminiImageProvider)
register_provider("jimeng", JimengProvider)
register_provider("kling", KlingProvider)
register_provider("stability", StabilityProvider)
register_provider("replicate", ReplicateProvider)
