"""
Replicate Provider。
通过 Replicate API 调用各种开源模型（Flux, SDXL, etc.）。

配置（.env）：
  REPLICATE_API_TOKEN=r8_...
  REPLICATE_MODEL=black-forest-labs/flux-1.1-pro
  REPLICATE_BASE_URL=https://api.replicate.com
"""

from __future__ import annotations

import base64
import os
import tempfile
import time

import httpx

from app.providers.base import BaseImageProvider
from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult
from app.core.config import settings


class ReplicateProvider(BaseImageProvider):
    """Replicate 图像生成 Provider。"""

    def __init__(self, config: dict | None = None):
        super().__init__("replicate", config)
        self.api_token = self.config.get("api_token") or getattr(settings, "REPLICATE_API_TOKEN", "")
        self.model = self.config.get("model") or getattr(settings, "REPLICATE_MODEL", "black-forest-labs/flux-1.1-pro")
        self.base_url = self.config.get("base_url") or getattr(settings, "REPLICATE_BASE_URL", "https://api.replicate.com")
        self.timeout = int(self.config.get("timeout", 300))

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        if not self.api_token:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_auth_error",
                error_message="REPLICATE_API_TOKEN 未配置",
            )

        try:
            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json",
                "Prefer": "wait",
            }

            prompt = request.prompt or "professional menswear product photo, clean white background, studio lighting"

            # 构建输入参数
            model_input = {
                "prompt": prompt,
                "width": min(request.width, 1440),
                "height": min(request.height, 1440),
                "num_outputs": 1,
                "output_format": request.output_format or "jpg",
                "output_quality": request.output_quality or 92,
            }

            if request.negative_prompt:
                model_input["negative_prompt"] = request.negative_prompt
            if request.seed:
                model_input["seed"] = request.seed

            # 图生图：传入参考图 URL 或 base64
            if request.input_image_path and os.path.exists(request.input_image_path):
                with open(request.input_image_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode()
                model_input["image"] = f"data:image/jpeg;base64,{img_b64}"
                model_input["prompt_strength"] = request.extra_params.get("strength", 0.7) if request.extra_params else 0.7

            # 提交预测
            payload = {
                "model": self.model,
                "input": model_input,
            }

            with httpx.Client(timeout=self.timeout) as client:
                # 使用 predictions API
                resp = client.post(
                    f"{self.base_url}/v1/predictions",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                prediction = resp.json()

            # 如果使用了 Prefer: wait，可能直接返回结果
            status = prediction.get("status")
            if status == "succeeded":
                return self._extract_output(prediction, request)

            # 否则轮询
            prediction_id = prediction.get("id")
            if not prediction_id:
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_generation_error",
                    error_message=f"Replicate 未返回 prediction ID: {str(prediction)[:200]}",
                )

            result = self._poll_prediction(prediction_id, headers)
            if result is None:
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_timeout",
                    error_message="Replicate 任务超时",
                )

            if result.get("status") == "failed":
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_generation_error",
                    error_message=f"Replicate 生成失败: {result.get('error', '')[:300]}",
                )

            return self._extract_output(result, request)

        except httpx.HTTPStatusError as e:
            return self._http_error(e)
        except Exception as e:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_unknown_error",
                error_message=f"Replicate 调用异常: {str(e)[:400]}",
            )

    def _poll_prediction(self, prediction_id: str, headers: dict) -> dict | None:
        """轮询 Replicate prediction 状态。"""
        url = f"{self.base_url}/v1/predictions/{prediction_id}"
        start = time.time()
        interval = 2

        with httpx.Client(timeout=30) as client:
            while time.time() - start < self.timeout:
                time.sleep(interval)
                resp = client.get(url, headers=headers)
                if resp.status_code != 200:
                    continue
                data = resp.json()
                status = data.get("status")
                if status in ("succeeded", "failed", "canceled"):
                    return data
                interval = min(interval + 1, 10)

        return None

    def _extract_output(self, prediction: dict, request: ImageGenerationRequest) -> ImageGenerationResult:
        """从 prediction 结果中提取图片。"""
        output = prediction.get("output")
        if not output:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_generation_error",
                error_message="Replicate 未返回输出",
            )

        # output 可能是 URL 列表或单个 URL
        img_url = output[0] if isinstance(output, list) else output

        # 下载图片
        with httpx.Client(timeout=60) as client:
            img_resp = client.get(img_url)
            img_bytes = img_resp.content

        ext = request.output_format or "jpg"
        tmp = tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False)
        tmp.write(img_bytes)
        tmp.close()

        return ImageGenerationResult(
            success=True, provider=self.provider_name,
            local_output_path=tmp.name,
            model_name=self.model,
            output_format=ext,
            provider_task_id=prediction.get("id"),
            raw_response={"metrics": prediction.get("metrics")},
        )

    def _http_error(self, e: httpx.HTTPStatusError) -> ImageGenerationResult:
        status = e.response.status_code
        cat = {401: "provider_auth_error", 402: "provider_quota_exceeded",
               429: "provider_rate_limited", 422: "provider_invalid_request",
               }.get(status, "provider_generation_error")
        return ImageGenerationResult(
            success=False, provider=self.provider_name,
            error_category=cat,
            error_message=f"Replicate HTTP {status}: {e.response.text[:200]}",
        )
