"""
模特视频 Provider 工厂。
根据 provider 名称创建对应的 Video Provider 实例。
"""

from __future__ import annotations

from app.providers.video.base import BaseVideoProvider


_VIDEO_REGISTRY: dict[str, type[BaseVideoProvider]] = {}


def register_video_provider(name: str, cls: type[BaseVideoProvider]):
    _VIDEO_REGISTRY[name] = cls


def create_video_provider(provider_name: str, config: dict | None = None) -> BaseVideoProvider:
    cls = _VIDEO_REGISTRY.get(provider_name)
    if cls is None:
        raise ValueError(
            f"未知的 Video Provider: {provider_name}。"
            f"可用: {list(_VIDEO_REGISTRY.keys())}"
        )
    return cls(config or {})


def get_available_video_providers() -> list[str]:
    return list(_VIDEO_REGISTRY.keys())


# --- 注册 ---
from app.providers.video.mock_video_provider import MockVideoProvider
from app.providers.video.kling_video_provider import KlingVideoProvider
from app.providers.video.jimeng_video_provider import JimengVideoProvider
from app.providers.video.replicate_video_provider import ReplicateVideoProvider

register_video_provider("mock", MockVideoProvider)
register_video_provider("kling", KlingVideoProvider)
register_video_provider("jimeng", JimengVideoProvider)
register_video_provider("replicate", ReplicateVideoProvider)
