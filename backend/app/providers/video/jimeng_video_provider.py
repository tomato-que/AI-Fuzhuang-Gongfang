"""
即梦 (Jimeng) 视频生成 Provider。
通过火山引擎 API 调用即梦视频生成。

配置（.env）:
  JIMENG_API_KEY=<access_key_id>:<secret_access_key>
  JIMENG_VIDEO_MODEL=video_general_v1
  JIMENG_VIDEO_BASE_URL=https://visual.volcengineapi.com
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import tempfile
import time
from datetime import datetime, timezone

import httpx

from app.providers.video.base import (
    BaseVideoProvider,
    VideoProviderRequest,
    VideoProviderResult,
)
from app.core.config import settings


class JimengVideoProvider(BaseVideoProvider):
    """即梦视频生成 Provider（火山引擎 API）。"""

    def __init__(self, config: dict | None = None):
        super().__init__(config or {})
        self.api_key = self.config.get("api_key") or settings.JIMENG_API_KEY
        self.model = self.config.get("model") or getattr(settings, "JIMENG_VIDEO_MODEL", "") or "video_general_v1"
        self.base_url = (
            self.config.get("base_url")
            or getattr(settings, "JIMENG_VIDEO_BASE_URL", "")
            or "https://visual.volcengineapi.com"
        )

    def generate(self, request: VideoProviderRequest) -> VideoProviderResult:
        if not self.api_key:
            return VideoProviderResult(
                success=False,
                error_code="AUTH_ERROR",
                error_message="JIMENG_API_KEY 未配置（格式: access_key_id:secret_access_key）",
            )

        try:
            parts = self.api_key.split(":", 1)
            if len(parts) != 2:
                return VideoProviderResult(
                    success=False,
                    error_code="AUTH_ERROR",
                    error_message="JIMENG_API_KEY 格式错误，应为 access_key_id:secret_access_key",
                )
            access_key, secret_key = parts

            # 读取输入图片
            if not request.input_image_path or not os.path.exists(request.input_image_path):
                return VideoProviderResult(
                    success=False,
                    error_code="INPUT_ERROR",
                    error_message="输入图片不存在",
                )

            with open(request.input_image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()

            req_body = {
                "req_key": self.model,
                "binary_data_base64": [img_b64],
                "prompt": request.prompt or "professional male model, natural walking motion",
                "duration": request.duration_seconds,
                "width": request.width,
                "height": request.height,
                "fps": request.fps,
            }

            if request.negative_prompt:
                req_body["negative_prompt"] = request.negative_prompt
            if request.seed:
                req_body["seed"] = request.seed

            body_str = json.dumps(req_body)

            # 提交任务
            headers = self._sign_request(
                access_key, secret_key,
                method="POST", path="/",
                query="Action=CVProcess&Version=2022-08-31",
                body=body_str,
            )
            headers["Content-Type"] = "application/json"

            url = f"{self.base_url}/?Action=CVProcess&Version=2022-08-31"

            with httpx.Client(timeout=30) as client:
                resp = client.post(url, headers=headers, content=body_str)
                resp.raise_for_status()

            data = resp.json()

            # 即梦视频可能是异步的，需要轮询
            if data.get("code") == 10000 or data.get("code") == 0:
                result_data = data.get("data", {})

                # 检查是否有 task_id（异步模式）
                task_id = result_data.get("task_id")
                if task_id:
                    result_data = self._poll_result(
                        task_id, access_key, secret_key, max_wait=300
                    )
                    if not result_data:
                        return VideoProviderResult(
                            success=False,
                            error_code="TIMEOUT",
                            error_message="即梦视频生成超时（300s）",
                        )

                # 提取视频数据
                video_url = result_data.get("video_url") or ""
                video_b64 = result_data.get("binary_data_base64", [""])[0] if result_data.get("binary_data_base64") else ""

                if video_url:
                    with httpx.Client(timeout=120) as client:
                        video_bytes = client.get(video_url).content
                elif video_b64:
                    video_bytes = base64.b64decode(video_b64)
                else:
                    return VideoProviderResult(
                        success=False,
                        error_code="NO_OUTPUT",
                        error_message="即梦未返回视频数据",
                    )

                video_tmp = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
                video_tmp.write(video_bytes)
                video_tmp.close()

                cover_path = self._extract_cover(video_tmp.name)

                return VideoProviderResult(
                    success=True,
                    output_video_path=video_tmp.name,
                    cover_image_path=cover_path,
                    provider_job_id=task_id or "jimeng_sync",
                    raw_metadata={"model": self.model},
                )
            else:
                return VideoProviderResult(
                    success=False,
                    error_code="API_ERROR",
                    error_message=f"即梦视频 API 错误: {data.get('message', str(data)[:200])}",
                )

        except httpx.HTTPStatusError as e:
            return VideoProviderResult(
                success=False,
                error_code=f"HTTP_{e.response.status_code}",
                error_message=f"即梦视频 HTTP {e.response.status_code}: {e.response.text[:200]}",
            )
        except Exception as e:
            return VideoProviderResult(
                success=False,
                error_code="UNKNOWN",
                error_message=f"即梦视频异常: {str(e)[:400]}",
            )

    def _poll_result(self, task_id: str, access_key: str, secret_key: str, max_wait: int = 300) -> dict | None:
        """轮询即梦异步任务结果。"""
        start = time.time()
        interval = 5

        while time.time() - start < max_wait:
            time.sleep(interval)

            req_body = json.dumps({"req_key": "query_task", "task_id": task_id})
            headers = self._sign_request(
                access_key, secret_key,
                method="POST", path="/",
                query="Action=CVProcess&Version=2022-08-31",
                body=req_body,
            )
            headers["Content-Type"] = "application/json"

            url = f"{self.base_url}/?Action=CVProcess&Version=2022-08-31"

            try:
                with httpx.Client(timeout=30) as client:
                    resp = client.post(url, headers=headers, content=req_body)
                    if resp.status_code != 200:
                        continue
                    data = resp.json().get("data", {})
                    status = data.get("status", "")
                    if status in ("done", "succeed", "success"):
                        return data
                    elif status in ("failed", "error"):
                        return None
            except Exception:
                pass

            interval = min(interval + 2, 15)

        return None

    def _sign_request(self, access_key: str, secret_key: str,
                      method: str, path: str, query: str, body: str) -> dict:
        """火山引擎 V4 签名。"""
        now = datetime.now(timezone.utc)
        date_str = now.strftime("%Y%m%dT%H%M%SZ")
        date_short = now.strftime("%Y%m%d")

        service = "cv"
        region = "cn-north-1"
        credential_scope = f"{date_short}/{region}/{service}/request"

        body_hash = hashlib.sha256(body.encode()).hexdigest()
        host = self.base_url.replace("https://", "").replace("http://", "").split("/")[0]

        headers_to_sign = {
            "host": host,
            "x-date": date_str,
            "x-content-sha256": body_hash,
            "content-type": "application/json",
        }

        signed_headers = ";".join(sorted(headers_to_sign.keys()))
        canonical_headers = "".join(f"{k}:{v}\n" for k, v in sorted(headers_to_sign.items()))

        canonical_request = f"{method}\n{path}\n{query}\n{canonical_headers}\n{signed_headers}\n{body_hash}"
        canonical_hash = hashlib.sha256(canonical_request.encode()).hexdigest()

        string_to_sign = f"HMAC-SHA256\n{date_str}\n{credential_scope}\n{canonical_hash}"

        def _hmac(key: bytes, msg: str) -> bytes:
            return hmac.new(key, msg.encode(), hashlib.sha256).digest()

        k_date = _hmac(secret_key.encode(), date_short)
        k_region = _hmac(k_date, region)
        k_service = _hmac(k_region, service)
        k_signing = _hmac(k_service, "request")

        signature = hmac.new(k_signing, string_to_sign.encode(), hashlib.sha256).hexdigest()

        authorization = (
            f"HMAC-SHA256 Credential={access_key}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )

        return {
            "Authorization": authorization,
            "X-Date": date_str,
            "X-Content-Sha256": body_hash,
            "Host": host,
        }

    def _extract_cover(self, video_path: str) -> str | None:
        """从视频提取第一帧作为封面。"""
        try:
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
