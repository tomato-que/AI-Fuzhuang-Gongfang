"""
可灵 (Kling) 智能改款 Provider。
使用可灵 AI 的图像编辑 API 实现改款。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import tempfile
import time

import httpx

from app.providers.restyle.base import BaseRestyleProvider, RestyleProviderRequest, RestyleProviderResult
from app.core.config import settings


class KlingRestyleProvider(BaseRestyleProvider):
    """通过可灵 AI 实现智能改款。"""

    def __init__(self, config: dict):
        super().__init__(config)
        self.api_key = config.get("api_key") or settings.KLING_API_KEY
        self.base_url = config.get("base_url") or settings.KLING_IMAGE_BASE_URL or "https://api.klingai.com"

    def generate(self, request: RestyleProviderRequest) -> RestyleProviderResult:
        if not self.api_key:
            return RestyleProviderResult(
                success=False,
                error_code="AUTH_ERROR",
                error_message="KLING_API_KEY 未配置",
            )

        try:
            token = self._create_jwt()
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            with open(request.input_image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()

            output_paths = []
            for i in range(request.output_count):
                payload = {
                    "model_name": "kling-v1",
                    "prompt": f"Redesign garment: {request.prompt}",
                    "image": img_b64,
                    "n": 1,
                    "aspect_ratio": self._pick_ratio(request.width, request.height),
                }
                if request.negative_prompt:
                    payload["negative_prompt"] = request.negative_prompt

                with httpx.Client(timeout=30) as client:
                    resp = client.post(
                        f"{self.base_url}/v1/images/generations",
                        headers=headers, json=payload,
                    )
                    resp.raise_for_status()
                    task_id = resp.json().get("data", {}).get("task_id")

                if not task_id:
                    raise Exception("可灵未返回 task_id")

                # 轮询
                result_data = self._poll(task_id, headers)
                if not result_data:
                    raise Exception("可灵任务超时")

                images = result_data.get("task_result", {}).get("images", [])
                if not images:
                    raise Exception("可灵未返回图片")

                img_url = images[0].get("url", "")
                if img_url:
                    with httpx.Client(timeout=60) as client:
                        img_bytes = client.get(img_url).content
                else:
                    img_bytes = base64.b64decode(images[0].get("b64_image", ""))

                tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                tmp.write(img_bytes)
                tmp.close()
                output_paths.append(tmp.name)

            return RestyleProviderResult(success=True, output_paths=output_paths)

        except Exception as e:
            return RestyleProviderResult(
                success=False,
                error_code="KLING_RESTYLE_ERROR",
                error_message=str(e)[:500],
            )

    def _create_jwt(self) -> str:
        parts = self.api_key.split(":", 1)
        if len(parts) != 2:
            raise ValueError("KLING_API_KEY 格式错误")
        ak, sk = parts
        now = int(time.time())
        header = {"alg": "HS256", "typ": "JWT"}
        payload = {"iss": ak, "exp": now + 1800, "nbf": now - 5}

        def _b64url(data: bytes) -> str:
            return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

        h = _b64url(json.dumps(header, separators=(",", ":")).encode())
        p = _b64url(json.dumps(payload, separators=(",", ":")).encode())
        msg = f"{h}.{p}"
        sig = hmac.new(sk.encode(), msg.encode(), hashlib.sha256).digest()
        return f"{msg}.{_b64url(sig)}"

    def _poll(self, task_id: str, headers: dict) -> dict | None:
        url = f"{self.base_url}/v1/images/generations/{task_id}"
        start = time.time()
        with httpx.Client(timeout=30) as client:
            while time.time() - start < 180:
                time.sleep(4)
                resp = client.get(url, headers=headers)
                if resp.status_code != 200:
                    continue
                data = resp.json().get("data", {})
                if data.get("task_status") == "succeed":
                    return data
                if data.get("task_status") in ("failed", "error"):
                    return None
        return None

    @staticmethod
    def _pick_ratio(w: int, h: int) -> str:
        ratio = w / max(h, 1)
        if ratio > 1.3:
            return "16:9"
        elif ratio < 0.77:
            return "9:16"
        return "1:1"
