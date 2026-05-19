"""
OpenAI 图像生成 Provider（gpt-image-1 / dall-e-3）。

支持：
  - gpt-image-1（默认）
  - dall-e-3
  - dall-e-2

配置（.env）：
  OPENAI_API_KEY=sk-...
  OPENAI_IMAGE_MODEL=gpt-image-1
  OPENAI_IMAGE_BASE_URL=          # 可选，用于兼容代理/中转
"""

from __future__ import annotations

import base64
import os
import tempfile
import time
from typing import Optional

import httpx

from app.providers.base import BaseImageProvider
from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult
from app.core.config import settings


class OpenAIImageProvider(BaseImageProvider):
    """OpenAI 图像生成 Provider。"""

    def __init__(self, config: dict | None = None):
        super().__init__("openai_image", config)
        self.api_key = self.config.get("api_key") or settings.OPENAI_API_KEY
        self.model = self.config.get("model") or settings.OPENAI_IMAGE_MODEL or "gpt-image-1"
        self.base_url = self.config.get("base_url") or settings.OPENAI_IMAGE_BASE_URL or "https://api.openai.com/v1"
        self.timeout = int(self.config.get("timeout", 120))

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        if not self.api_key:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_auth_error",
                error_message="OPENAI_API_KEY 未配置",
            )

        # 读取输入图片（base64）
        try:
            with open(request.input_image_path, "rb") as f:
                image_data = f.read()
            image_b64 = base64.b64encode(image_data).decode()
        except Exception as e:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_invalid_request",
                error_message=f"读取输入图片失败: {e}",
            )

        prompt = request.prompt or "professional menswear product photo, clean white background"

        # 确定尺寸（OpenAI 支持固定尺寸）
        size = self._pick_size(request.width, request.height)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        # gpt-image-1 / gpt-image-2 支持 image edit（输入图 + prompt），其他只支持文生图
        if self.model.startswith("gpt-image-"):
            return self._generate_with_edit(request, image_b64, prompt, size, headers)
        else:
            return self._generate_text_to_image(request, prompt, size, headers)

    def _generate_with_edit(self, request, image_b64, prompt, size, headers) -> ImageGenerationResult:
        """gpt-image-1: 使用 /images/edits 接口（图生图）"""
        import io
        # 将 base64 转回 bytes 用于 multipart
        image_bytes = base64.b64decode(image_b64)

        url = f"{self.base_url}/images/edits"

        try:
            with httpx.Client(timeout=self.timeout) as client:
                files = {
                    "image": ("input.jpg", image_bytes, "image/jpeg"),
                }
                data = {
                    "model": self.model,
                    "prompt": prompt,
                    "n": "1",
                    "size": size,
                    "response_format": "b64_json",
                }
                # gpt-image-1 的 edit 接口需要 Bearer token 在 header
                resp = client.post(url, headers={"Authorization": headers["Authorization"]},
                                   files=files, data=data)
                resp.raise_for_status()
                result_data = resp.json()

            b64_img = result_data["data"][0]["b64_json"]
            return self._save_b64_image(b64_img, request, result_data)

        except httpx.HTTPStatusError as e:
            return self._http_error(e)
        except Exception as e:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_generation_error",
                error_message=str(e),
            )

    def _generate_text_to_image(self, request, prompt, size, headers) -> ImageGenerationResult:
        """dall-e-3 / dall-e-2: /images/generations 接口"""
        url = f"{self.base_url}/images/generations"
        payload = {
            "model": self.model,
            "prompt": prompt,
            "n": 1,
            "size": size,
            "response_format": "b64_json",
        }
        if self.model == "dall-e-3":
            payload["quality"] = "hd"

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, headers=headers, json=payload)
                resp.raise_for_status()
                result_data = resp.json()

            b64_img = result_data["data"][0]["b64_json"]
            return self._save_b64_image(b64_img, request, result_data)

        except httpx.HTTPStatusError as e:
            return self._http_error(e)
        except Exception as e:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_generation_error",
                error_message=str(e),
            )

    def _save_b64_image(self, b64_img: str, request: ImageGenerationRequest, raw: dict) -> ImageGenerationResult:
        img_bytes = base64.b64decode(b64_img)
        ext = request.output_format or "jpg"
        tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
        tmp.write(img_bytes)
        tmp.close()
        return ImageGenerationResult(
            success=True, provider=self.provider_name,
            local_output_path=tmp.name,
            output_format=ext,
            raw_response={"usage": raw.get("usage"), "model": self.model},
            model_name=self.model,
        )

    def _http_error(self, e: httpx.HTTPStatusError) -> ImageGenerationResult:
        status = e.response.status_code
        try:
            body = e.response.json()
            msg = body.get("error", {}).get("message", str(e))
        except Exception:
            msg = str(e)
        cat = {
            401: "provider_auth_error",
            429: "provider_rate_limited",
            400: "provider_invalid_request",
        }.get(status, "provider_generation_error")
        return ImageGenerationResult(
            success=False, provider=self.provider_name,
            error_category=cat, error_message=msg,
        )

    @staticmethod
    def _pick_size(width: int, height: int) -> str:
        """选择最接近的 OpenAI 支持尺寸"""
        ratio = width / max(height, 1)
        if ratio > 1.2:
            return "1792x1024"
        elif ratio < 0.8:
            return "1024x1792"
        return "1024x1024"
