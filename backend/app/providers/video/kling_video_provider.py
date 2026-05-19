"""
可灵 (Kling) 视频生成 Provider。
使用快手可灵 API 生成模特视频。

配置（.env）:
  KLING_API_KEY=<access_key>:<secret_key>
  KLING_VIDEO_MODEL=kling-v1
  KLING_VIDEO_BASE_URL=https://api.klingai.com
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

from app.providers.video.base import (
    BaseVideoProvider,
    VideoProviderRequest,
    VideoProviderResult,
)
from app.core.config import settings


class KlingVideoProvider(BaseVideoProvider):
    """快手可灵视频生成 Provider。"""

    def __init__(self, config: dict | None = None):
        super().__init__(config or {})
        self.api_key = self.config.get("api_key") or settings.KLING_API_KEY
        self.model = self.config.get("model") or getattr(settings, "KLING_VIDEO_MODEL", "") or "kling-v1"
        self.base_url = (
            self.config.get("base_url")
            or getattr(settings, "KLING_VIDEO_BASE_URL", "")
            or "https://api.klingai.com"
        )

    def generate(self, request: VideoProviderRequest) -> VideoProviderResult:
        if not self.api_key:
            return VideoProviderResult(
                success=False,
                error_code="AUTH_ERROR",
                error_message="KLING_API_KEY 未配置（格式: access_key:secret_key）",
            )

        try:
            token = self._create_jwt()
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            }

            # 读取输入图片
            if not request.input_image_path or not os.path.exists(request.input_image_path):
                return VideoProviderResult(
                    success=False,
                    error_code="INPUT_ERROR",
                    error_message="输入图片不存在",
                )

            with open(request.input_image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()

            payload = {
                "model_name": self.model,
                "image": img_b64,
                "prompt": request.prompt or "professional male model walking, natural movement",
                "duration": str(request.duration_seconds),
                "mode": "std",
                "cfg_scale": 0.5,
            }

            if request.negative_prompt:
                payload["negative_prompt"] = request.negative_prompt

            # 提交视频生成任务
            endpoint = f"{self.base_url}/v1/videos/image2video"
            with httpx.Client(timeout=30) as client:
                resp = client.post(endpoint, headers=headers, json=payload)
                resp.raise_for_status()
                submit_data = resp.json()

            task_id = submit_data.get("data", {}).get("task_id")
            if not task_id:
                return VideoProviderResult(
                    success=False,
                    error_code="SUBMIT_ERROR",
                    error_message=f"可灵未返回 task_id: {json.dumps(submit_data)[:200]}",
                )

            # 轮询结果（视频生成较慢，最多等 5 分钟）
            result_data = self._poll_video_result(task_id, headers, max_wait=300)
            if not result_data:
                return VideoProviderResult(
                    success=False,
                    error_code="TIMEOUT",
                    error_message="可灵视频生成超时（300s）",
                )

            # 下载视频
            videos = result_data.get("task_result", {}).get("videos", [])
            if not videos:
                return VideoProviderResult(
                    success=False,
                    error_code="NO_OUTPUT",
                    error_message="可灵未返回视频",
                )

            video_url = videos[0].get("url", "")
            if not video_url:
                return VideoProviderResult(
                    success=False,
                    error_code="NO_URL",
                    error_message="可灵视频 URL 为空",
                )

            # 下载视频文件
            with httpx.Client(timeout=120) as client:
                video_bytes = client.get(video_url).content

            video_tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
            video_tmp.write(video_bytes)
            video_tmp.close()

            # 提取封面（取第一帧）
            cover_path = self._extract_cover(video_tmp.name)

            return VideoProviderResult(
                success=True,
                output_video_path=video_tmp.name,
                cover_image_path=cover_path,
                provider_job_id=task_id,
                raw_metadata={"model": self.model, "duration": request.duration_seconds},
            )

        except httpx.HTTPStatusError as e:
            status = e.response.status_code
            return VideoProviderResult(
                success=False,
                error_code=f"HTTP_{status}",
                error_message=f"可灵视频 HTTP {status}: {e.response.text[:200]}",
            )
        except Exception as e:
            return VideoProviderResult(
                success=False,
                error_code="UNKNOWN",
                error_message=f"可灵视频异常: {str(e)[:400]}",
            )

    def _create_jwt(self) -> str:
        """生成可灵 API JWT token。"""
        parts = self.api_key.split(":", 1)
        if len(parts) != 2:
            raise ValueError("KLING_API_KEY 格式错误，应为 access_key:secret_key")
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

    def _poll_video_result(self, task_id: str, headers: dict, max_wait: int = 300) -> dict | None:
        """轮询可灵视频任务结果。"""
        url = f"{self.base_url}/v1/videos/image2video/{task_id}"
        start = time.time()
        interval = 5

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
                interval = min(interval + 2, 15)

        return None

    def _extract_cover(self, video_path: str) -> str | None:
        """从视频提取第一帧作为封面。"""
        try:
            from PIL import Image
            import subprocess

            cover_path = video_path.replace(".mp4", "_cover.jpg")
            subprocess.run(
                ["ffmpeg", "-i", video_path, "-vframes", "1", "-y", cover_path],
                capture_output=True, timeout=30
            )
            if os.path.exists(cover_path):
                return cover_path
        except Exception:
            pass

        # fallback: 生成占位封面
        try:
            from PIL import Image, ImageDraw
            img = Image.new("RGB", (1080, 1920), (200, 200, 200))
            draw = ImageDraw.Draw(img)
            draw.text((400, 900), "Video Cover", fill=(80, 80, 80))
            cover_path = video_path.replace(".mp4", "_cover.jpg")
            img.save(cover_path, "JPEG", quality=85)
            return cover_path
        except Exception:
            return None
