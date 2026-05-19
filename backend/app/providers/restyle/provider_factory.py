"""
智能改款 Provider 工厂。
根据 provider 名称创建对应的 Restyle Provider 实例。
"""

from __future__ import annotations

from app.providers.restyle.base import BaseRestyleProvider


_RESTYLE_REGISTRY: dict[str, type[BaseRestyleProvider]] = {}


def register_restyle_provider(name: str, cls: type[BaseRestyleProvider]):
    _RESTYLE_REGISTRY[name] = cls


def create_restyle_provider(provider_name: str, config: dict | None = None) -> BaseRestyleProvider:
    cls = _RESTYLE_REGISTRY.get(provider_name)
    if cls is None:
        raise ValueError(
            f"未知的 Restyle Provider: {provider_name}。"
            f"可用: {list(_RESTYLE_REGISTRY.keys())}"
        )
    return cls(config or {})


def get_available_restyle_providers() -> list[str]:
    return list(_RESTYLE_REGISTRY.keys())


# --- 注册 ---
from app.providers.restyle.mock_restyle_provider import MockRestyleProvider
from app.providers.restyle.comfyui_restyle_provider import ComfyUIRestyleProvider
from app.providers.restyle.openai_restyle_provider import OpenAIRestyleProvider
from app.providers.restyle.kling_restyle_provider import KlingRestyleProvider
from app.providers.restyle.jimeng_restyle_provider import JimengRestyleProvider

register_restyle_provider("mock", MockRestyleProvider)
register_restyle_provider("comfyui", ComfyUIRestyleProvider)
register_restyle_provider("openai", OpenAIRestyleProvider)
register_restyle_provider("kling", KlingRestyleProvider)
register_restyle_provider("jimeng", JimengRestyleProvider)
