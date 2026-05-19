"""
Kling Provider（快手可灵 API）。
支持图像生成和图像编辑。

配置（.env）：
  KLING_API_KEY=<access_key>:<secret_key>
  KLING_IMAGE_MODEL=kling-v1
  KLING_IMAGE_BASE_URL=https://api.klingai.com
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import tempfile
import time
import uuid
from datetime import datetime, timezone

import httpx

from app.providers.base import BaseImageProvider
from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult
from app.core.config import settings


class KlingProvider(BaseImageProvider):
    """快手可灵图像生成 Provider。"""

    def __init__(self, config: dict | None = None):
        super().__init__("kling", config)
        self.api_key = self.config.get("api_key") or settings.KLING_API_KEY
        self.model = self.config.get("model") or settings.KLING_IMAGE_MODEL or "kling-v1"
        self.base_url = self.config.get("base_url") or settings.KLING_IMAGE_BASE_URL or "https://api.klingai.com"
        self.timeout = int(self.config.get("timeout", 180))

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        if not self.api_key:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_auth_error",
                error_message="KLING_API_KEY 未配置（格式: access_key:secret_key）",
            )

        try:
            # 生成 JWT token
            token = self._create_jwt()

            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            prompt = request.prompt or "professional menswear product photo, clean white background"

            # 构建请求
            payload = {
                "model_name": self.model,
                "prompt": prompt,
                "n": 1,
                "aspect_ratio": self._pick_aspect_ratio(request.width, request.height),
            }

            if request.negative_prompt:
                payload["negative_prompt"] = request.negative_prompt

            # 图生图：附带参考图
            if request.input_image_path and os.path.exists(request.input_image_path):
                with open(request.input_image_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode()
                payload["image"] = img_b64
                endpoint = f"{self.base_url}/v1/images/kolors-virtual-try-on"
            else:
                endpoint = f"{self.base_url}/v1/images/generations"

            # 提交任务
            with httpx.Client(timeout=30) as client:
                resp = client.post(endpoint, headers=headers, json=payload)
                resp.raise_for_status()
                submit_data = resp.json()

            task_id = submit_data.get("data", {}).get("task_id")
            if not task_id:
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_generation_error",
                    error_message=f"可灵未返回 task_id: {json.dumps(submit_data)[:300]}",
                )

            # 轮询结果
            result_data = self._poll_result(task_id, headers)
            if not result_data:
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_timeout",
                    error_message="可灵任务超时（180s）",
                )

            # 下载图片
            images = result_data.get("task_result", {}).get("images", [])
            if not images:
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_generation_error",
                    error_message="可灵未返回图片",
                )

            img_url = images[0].get("url")
            if not img_url:
                img_b64 = images[0].get("b64_image", "")
                if img_b64:
                    img_bytes = base64.b64decode(img_b64)
                else:
                    return ImageGenerationResult(
                        success=False, provider=self.provider_name,
                        error_category="provider_generation_error",
                        error_message="可灵图片数据为空",
                    )
            else:
                with httpx.Client(timeout=60) as client:
                    img_bytes = client.get(img_url).content

            ext = request.output_format or "jpg"
            tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
            tmp.write(img_bytes)
            tmp.close()

            return ImageGenerationResult(
                success=True, provider=self.provider_name,
                local_output_path=tmp.name,
                model_name=self.model,
                output_format=ext,
                provider_task_id=task_id,
            )

        except httpx.HTTPStatusError as e:
            return self._http_error(e)
        except Exception as e:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_unknown_error",
                error_message=f"可灵调用异常: {str(e)[:400]}",
            )

    def _create_jwt(self) -> str:
        """生成可灵 API 的 JWT token。"""
        parts = self.api_key.split(":", 1)
        if len(parts) != 2:
            raise ValueError("KLING_API_KEY 格式错误，应为 access_key:secret_key")
        ak, sk = parts

        now = int(time.time())
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "iss": ak,
            "exp": now + 1800,
            "nbf": now - 5,
        }

        def _b64url(data: bytes) -> str:
            return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

        h = _b64url(json.dumps(header, separators=(",", ":")).encode())
        p = _b64url(json.dumps(payload, separators=(",", ":")).encode())
        msg = f"{h}.{p}"
        sig = hmac.new(sk.encode(), msg.encode(), hashlib.sha256).digest()
        return f"{msg}.{_b64url(sig)}"

    def _poll_result(self, task_id: str, headers: dict, max_wait: int = 180) -> dict | None:
        """轮询可灵任务结果。"""
        url = f"{self.base_url}/v1/images/generations/{task_id}"
        start = time.time()
        interval = 3

        with httpx.Client(timeout=30) as client:
            while time.time() - start < max_wait:
                time.sleep(interval)
                resp = client.get(url, headers=headers)
                if resp.status_code != 200:
                    continue
                data = resp.json().get("data", {})
                status = data.get("task_status")
                if status == "succeed":
                    return data
                elif status in ("failed", "error"):
                    return None
                interval = min(interval + 1, 10)

        return None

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

    def _http_error(self, e: httpx.HTTPStatusError) -> ImageGenerationResult:
        status = e.response.status_code
        cat = {401: "provider_auth_error", 429: "provider_rate_limited",
               400: "provider_invalid_request"}.get(status, "provider_generation_error")
        return ImageGenerationResult(
            success=False, provider=self.provider_name,
            error_category=cat,
            error_message=f"可灵 HTTP {status}: {e.response.text[:200]}",
        )
