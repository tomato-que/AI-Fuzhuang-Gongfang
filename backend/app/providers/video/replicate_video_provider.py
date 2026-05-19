"""
Replicate 视频生成 Provider。
通过 Replicate API 调用视频生成模型（如 Stable Video Diffusion, AnimateDiff 等）。

配置（.env）：
  REPLICATE_API_TOKEN=r8_...
  REPLICATE_VIDEO_MODEL=stability-ai/stable-video-diffusion
"""

from __future__ import annotations

import base64
import os
import tempfile
import time

import httpx

from app.providers.video.base import BaseVideoProvider, VideoProviderRequest, VideoProviderResult
from app.core.config import settings


class ReplicateVideoProvider(BaseVideoProvider):
    """Replicate 视频生成 Provider。"""

    def __init__(self, config: dict):
        super().__init__(config)
        self.api_token = config.get("api_token") or getattr(settings, "REPLICATE_API_TOKEN", "")
        self.model = config.get("video_model") or getattr(settings, "REPLICATE_VIDEO_MODEL", "stability-ai/stable-video-diffusion")
        self.base_url = config.get("base_url") or getattr(settings, "REPLICATE_BASE_URL", "https://api.replicate.com")
        self.timeout = int(config.get("timeout", 600))

    def generate(self, request: VideoProviderRequest) -> VideoProviderResult:
        if not self.api_token:
            return VideoProviderResult(
                success=False,
                error_code="AUTH_ERROR",
                error_message="REPLICATE_API_TOKEN 未配置",
            )

        try:
            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json",
            }

            # 读取输入图片
            with open(request.input_image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()

            model_input = {
                "input_image": f"data:image/jpeg;base64,{img_b64}",
                "fps": request.fps,
                "motion_bucket_id": 127,
                "cond_aug": 0.02,
                "decoding_t": 7,
                "num_frames": request.duration_seconds * request.fps,
            }

            if request.prompt:
                model_input["prompt"] = request.prompt
            if request.seed:
                model_input["seed"] = request.seed

            payload = {
                "model": self.model,
                "input": model_input,
            }

            # 提交预测
            with httpx.Client(timeout=30) as client:
                resp = client.post(
                    f"{self.base_url}/v1/predictions",
                    headers=headers, json=payload,
                )
                resp.raise_for_status()
                prediction = resp.json()

            prediction_id = prediction.get("id")
            if not prediction_id:
                return VideoProviderResult(
                    success=False,
                    error_code="NO_PREDICTION_ID",
                    error_message="Replicate 未返回 prediction ID",
                )

            # 如果直接返回了结果
            if prediction.get("status") == "succeeded":
                return self._extract_output(prediction)

            # 轮询
            result = self._poll(prediction_id, headers)
            if result is None:
                return VideoProviderResult(
                    success=False,
                    error_code="TIMEOUT",
                    error_message="Replicate 视频生成超时",
                )

            if result.get("status") == "failed":
                return VideoProviderResult(
                    success=False,
                    error_code="GENERATION_FAILED",
                    error_message=f"Replicate 生成失败: {result.get('error', '')[:300]}",
                )

            return self._extract_output(result)

        except Exception as e:
            return VideoProviderResult(
                success=False,
                error_code="REPLICATE_VIDEO_ERROR",
                error_message=str(e)[:500],
            )

    def _poll(self, prediction_id: str, headers: dict) -> dict | None:
        url = f"{self.base_url}/v1/predictions/{prediction_id}"
        start = time.time()
        interval = 5

        with httpx.Client(timeout=30) as client:
            while time.time() - start < self.timeout:
                time.sleep(interval)
                try:
                    resp = client.get(url, headers=headers)
                    if resp.status_code != 200:
                        continue
                    data = resp.json()
                    status = data.get("status")
                    if status in ("succeeded", "failed", "canceled"):
                        return data
                except Exception:
                    pass
                interval = min(interval + 2, 15)

        return None

    def _extract_output(self, prediction: dict) -> VideoProviderResult:
        output = prediction.get("output")
        if not output:
            return VideoProviderResult(
                success=False,
                error_code="NO_OUTPUT",
                error_message="Replicate 未返回视频输出",
            )

        video_url = output if isinstance(output, str) else output[0] if isinstance(output, list) else None
        if not video_url:
            return VideoProviderResult(
                success=False,
                error_code="NO_VIDEO_URL",
                error_message="Replicate 视频 URL 为空",
            )

        # 下载视频
        with httpx.Client(timeout=120) as client:
            video_bytes = client.get(video_url).content

        video_tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        video_tmp.write(video_bytes)
        video_tmp.close()

        return VideoProviderResult(
            success=True,
            output_video_path=video_tmp.name,
            provider_job_id=prediction.get("id"),
        )
