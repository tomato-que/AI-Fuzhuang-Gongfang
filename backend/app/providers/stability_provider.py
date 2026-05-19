"""
Stability AI Provider（Stable Diffusion 3 / SDXL）。
通过 Stability AI 官方 REST API 调用。

配置（.env）：
  STABILITY_API_KEY=sk-...
  STABILITY_MODEL=sd3-large  # sd3-large, sd3-medium, sdxl-1.0, core
  STABILITY_BASE_URL=https://api.stability.ai
"""

from __future__ import annotations

import base64
import os
import tempfile

import httpx

from app.providers.base import BaseImageProvider
from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult
from app.core.config import settings


class StabilityProvider(BaseImageProvider):
    """Stability AI 图像生成 Provider。"""

    def __init__(self, config: dict | None = None):
        super().__init__("stability", config)
        self.api_key = self.config.get("api_key") or getattr(settings, "STABILITY_API_KEY", "")
        self.model = self.config.get("model") or getattr(settings, "STABILITY_MODEL", "sd3-large")
        self.base_url = self.config.get("base_url") or getattr(settings, "STABILITY_BASE_URL", "https://api.stability.ai")
        self.timeout = int(self.config.get("timeout", 120))

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        if not self.api_key:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_auth_error",
                error_message="STABILITY_API_KEY 未配置",
            )

        try:
            prompt = request.prompt or "professional menswear product photo, clean white background, studio lighting"

            # SD3 使用 /v2beta/stable-image/generate 接口
            if self.model.startswith("sd3"):
                return self._generate_sd3(request, prompt)
            elif self.model == "core":
                return self._generate_core(request, prompt)
            else:
                return self._generate_sdxl(request, prompt)

        except httpx.HTTPStatusError as e:
            return self._http_error(e)
        except Exception as e:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_unknown_error",
                error_message=f"Stability AI 调用异常: {str(e)[:400]}",
            )

    def _generate_sd3(self, request: ImageGenerationRequest, prompt: str) -> ImageGenerationResult:
        """Stable Diffusion 3 API"""
        url = f"{self.base_url}/v2beta/stable-image/generate/sd3"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }

        data = {
            "prompt": prompt,
            "model": self.model,
            "output_format": "png",
            "aspect_ratio": self._pick_aspect_ratio(request.width, request.height),
        }

        if request.negative_prompt:
            data["negative_prompt"] = request.negative_prompt
        if request.seed:
            data["seed"] = str(request.seed)

        files = {}
        # 图生图
        if request.input_image_path and os.path.exists(request.input_image_path):
            with open(request.input_image_path, "rb") as f:
                files["image"] = ("input.png", f.read(), "image/png")
            data["mode"] = "image-to-image"
            data["strength"] = str(request.extra_params.get("strength", 0.7) if request.extra_params else 0.7)

        with httpx.Client(timeout=self.timeout) as client:
            if files:
                resp = client.post(url, headers=headers, data=data, files=files)
            else:
                resp = client.post(url, headers=headers, data=data)
            resp.raise_for_status()

        result = resp.json()
        if "image" not in result:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_generation_error",
                error_message=f"Stability 未返回图片: {str(result)[:200]}",
            )

        img_bytes = base64.b64decode(result["image"])
        return self._save_image(img_bytes, request, result.get("seed"))

    def _generate_core(self, request: ImageGenerationRequest, prompt: str) -> ImageGenerationResult:
        """Stable Image Core API"""
        url = f"{self.base_url}/v2beta/stable-image/generate/core"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }

        data = {
            "prompt": prompt,
            "output_format": "png",
            "aspect_ratio": self._pick_aspect_ratio(request.width, request.height),
        }

        if request.negative_prompt:
            data["negative_prompt"] = request.negative_prompt

        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, data=data)
            resp.raise_for_status()

        result = resp.json()
        img_bytes = base64.b64decode(result["image"])
        return self._save_image(img_bytes, request, result.get("seed"))

    def _generate_sdxl(self, request: ImageGenerationRequest, prompt: str) -> ImageGenerationResult:
        """SDXL 1.0 API (legacy)"""
        url = f"{self.base_url}/v1/generation/stable-diffusion-xl-1024-v1-0/text-to-image"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        w, h = self._pick_sdxl_size(request.width, request.height)
        payload = {
            "text_prompts": [
                {"text": prompt, "weight": 1.0},
            ],
            "cfg_scale": 7,
            "width": w,
            "height": h,
            "samples": 1,
            "steps": 30,
        }

        if request.negative_prompt:
            payload["text_prompts"].append({"text": request.negative_prompt, "weight": -1.0})
        if request.seed:
            payload["seed"] = request.seed

        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()

        result = resp.json()
        artifacts = result.get("artifacts", [])
        if not artifacts:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_generation_error",
                error_message="SDXL 未返回图片",
            )

        img_bytes = base64.b64decode(artifacts[0]["base64"])
        return self._save_image(img_bytes, request, artifacts[0].get("seed"))

    def _save_image(self, img_bytes: bytes, request: ImageGenerationRequest, seed=None) -> ImageGenerationResult:
        ext = request.output_format or "png"
        tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
        tmp.write(img_bytes)
        tmp.close()
        return ImageGenerationResult(
            success=True, provider=self.provider_name,
            local_output_path=tmp.name,
            model_name=self.model,
            output_format=ext,
            raw_response={"seed": seed} if seed else None,
        )

    def _pick_aspect_ratio(self, w: int, h: int) -> str:
        ratio = w / max(h, 1)
        if ratio > 1.5:
            return "16:9"
        elif ratio > 1.2:
            return "4:3"
        elif ratio < 0.67:
            return "9:16"
        elif ratio < 0.83:
            return "3:4"
        return "1:1"

    def _pick_sdxl_size(self, w: int, h: int) -> tuple[int, int]:
        """SDXL 支持的尺寸必须是 64 的倍数，总像素 ~1M"""
        ratio = w / max(h, 1)
        if ratio > 1.3:
            return 1344, 768
        elif ratio < 0.77:
            return 768, 1344
        return 1024, 1024

    def _http_error(self, e: httpx.HTTPStatusError) -> ImageGenerationResult:
        status = e.response.status_code
        cat = {401: "provider_auth_error", 402: "provider_quota_exceeded",
               429: "provider_rate_limited", 400: "provider_invalid_request",
               }.get(status, "provider_generation_error")
        return ImageGenerationResult(
            success=False, provider=self.provider_name,
            error_category=cat,
            error_message=f"Stability HTTP {status}: {e.response.text[:200]}",
        )
