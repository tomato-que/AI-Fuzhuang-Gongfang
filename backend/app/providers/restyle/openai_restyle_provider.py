"""
OpenAI 智能改款 Provider。
使用 gpt-image-1 的图像编辑能力实现服装改款。
"""

from __future__ import annotations

import base64
import os
import tempfile
import uuid

from app.providers.restyle.base import (
    BaseRestyleProvider,
    RestyleProviderRequest,
    RestyleProviderResult,
)
from app.core.config import settings


class OpenAIRestyleProvider(BaseRestyleProvider):
    """使用 OpenAI gpt-image-1 实现智能改款。"""

    def __init__(self, config: dict | None = None):
        super().__init__(config or {})
        self.api_key = self.config.get("api_key") or settings.OPENAI_API_KEY
        self.model = self.config.get("model") or settings.OPENAI_IMAGE_MODEL or "gpt-image-1"
        self.base_url = (
            self.config.get("base_url")
            or settings.OPENAI_IMAGE_BASE_URL
            or "https://api.openai.com/v1"
        )

    def generate(self, request: RestyleProviderRequest) -> RestyleProviderResult:
        if not self.api_key:
            return RestyleProviderResult(
                success=False,
                error_code="AUTH_ERROR",
                error_message="OPENAI_API_KEY 未配置",
            )

        try:
            import openai
        except ImportError:
            return RestyleProviderResult(
                success=False,
                error_code="SDK_MISSING",
                error_message="请先安装 openai SDK: pip install openai",
            )

        try:
            client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url if self.base_url else None,
            )

            output_paths = []

            for i in range(request.output_count):
                with open(request.input_image_path, "rb") as f:
                    response = client.images.edit(
                        model=self.model,
                        image=f,
                        prompt=request.prompt,
                        size="1024x1024",
                        n=1,
                    )

                image_data = response.data[0]
                if hasattr(image_data, "b64_json") and image_data.b64_json:
                    img_bytes = base64.b64decode(image_data.b64_json)
                elif hasattr(image_data, "url") and image_data.url:
                    import httpx
                    img_bytes = httpx.get(image_data.url, timeout=60).content
                else:
                    continue

                output_path = os.path.join(
                    os.path.dirname(request.input_image_path),
                    f"restyle_openai_{uuid.uuid4().hex}_{i}.png"
                )
                with open(output_path, "wb") as f:
                    f.write(img_bytes)
                output_paths.append(output_path)

            if not output_paths:
                return RestyleProviderResult(
                    success=False,
                    error_code="NO_OUTPUT",
                    error_message="OpenAI 未返回改款图片",
                )

            return RestyleProviderResult(
                success=True,
                output_paths=output_paths,
                provider_job_id=f"openai_restyle_{uuid.uuid4().hex}",
                raw_metadata={"model": self.model, "count": len(output_paths)},
            )

        except Exception as e:
            return RestyleProviderResult(
                success=False,
                error_code="OPENAI_ERROR",
                error_message=f"OpenAI 改款异常: {str(e)[:400]}",
            )
