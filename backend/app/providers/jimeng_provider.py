"""
即梦 (Jimeng) Provider。
通过火山引擎 (Volcano Engine) 官方 API 调用即梦图像生成。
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


class JimengProvider(BaseImageProvider):
    """
    即梦图像生成 Provider（火山引擎 API）。

    通过火山引擎视觉智能开放平台调用即梦模型。

    配置（.env）:
      JIMENG_API_KEY=<access_key_id>:<secret_access_key>
      JIMENG_IMAGE_MODEL=high_aes_general_v21  # 或 high_aes_general_v20
      JIMENG_IMAGE_BASE_URL=https://visual.volcengineapi.com
    """

    def __init__(self, config: dict | None = None):
        super().__init__("jimeng", config)
        self.api_key = settings.JIMENG_API_KEY
        self.model = settings.JIMENG_IMAGE_MODEL or "high_aes_general_v21"
        self.base_url = settings.JIMENG_IMAGE_BASE_URL or "https://visual.volcengineapi.com"

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        if not self.api_key:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_auth_error",
                error_message="JIMENG_API_KEY 未配置（格式: access_key_id:secret_access_key）"
            )

        try:
            # 解析 key
            parts = self.api_key.split(":", 1)
            if len(parts) != 2:
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_auth_error",
                    error_message="JIMENG_API_KEY 格式错误，应为 access_key_id:secret_access_key"
                )
            access_key, secret_key = parts

            prompt = request.prompt or "专业男装产品照，纯白背景，高清"

            # 构建请求体
            req_body = {
                "req_key": self.model,
                "prompt": prompt,
                "width": min(request.width, 2048),
                "height": min(request.height, 2048),
                "return_url": False,
                "num": 1,
            }

            if request.negative_prompt:
                req_body["negative_prompt"] = request.negative_prompt
            if request.seed:
                req_body["seed"] = request.seed

            # 如果有参考图，转为 base64
            if request.input_image_path and os.path.exists(request.input_image_path):
                with open(request.input_image_path, "rb") as f:
                    img_b64 = base64.b64encode(f.read()).decode()
                req_body["binary_data_base64"] = [img_b64]
                req_body["req_key"] = self.model + "_i2i" if "_i2i" not in self.model else self.model

            body_str = json.dumps(req_body)

            # 火山引擎签名
            headers = self._sign_request(
                access_key, secret_key,
                method="POST",
                path="/",
                query="Action=CVProcess&Version=2022-08-31",
                body=body_str,
            )
            headers["Content-Type"] = "application/json"

            url = f"{self.base_url}/?Action=CVProcess&Version=2022-08-31"

            with httpx.Client(timeout=120.0) as client:
                resp = client.post(url, headers=headers, content=body_str)
                resp.raise_for_status()

            data = resp.json()

            if data.get("code") != 10000 and data.get("code") != 0:
                return ImageGenerationResult(
                    success=False, provider=self.provider_name,
                    error_category="provider_generation_error",
                    error_message=f"即梦 API 错误: {data.get('message', str(data)[:300])}"
                )

            # 提取图片
            result_data = data.get("data", {})
            binary_list = result_data.get("binary_data_base64", [])
            if not binary_list:
                image_urls = result_data.get("image_urls", [])
                if image_urls:
                    with httpx.Client(timeout=60) as client:
                        img_resp = client.get(image_urls[0])
                        img_bytes = img_resp.content
                else:
                    return ImageGenerationResult(
                        success=False, provider=self.provider_name,
                        error_category="provider_generation_error",
                        error_message="即梦未返回图片数据"
                    )
            else:
                img_bytes = base64.b64decode(binary_list[0])

            suffix = f".{request.output_format or 'jpg'}"
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
            tmp.write(img_bytes)
            tmp.close()

            return ImageGenerationResult(
                success=True, provider=self.provider_name,
                local_output_path=tmp.name,
                model_name=self.model,
                output_format=request.output_format or "jpg",
            )

        except httpx.HTTPStatusError as e:
            return self._handle_http_error(e)
        except Exception as e:
            return ImageGenerationResult(
                success=False, provider=self.provider_name,
                error_category="provider_unknown_error",
                error_message=f"即梦调用异常: {str(e)[:400]}"
            )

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

        headers_to_sign = {
            "host": self.base_url.replace("https://", "").replace("http://", "").split("/")[0],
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
            "Host": headers_to_sign["host"],
        }

    def _handle_http_error(self, e: httpx.HTTPStatusError) -> ImageGenerationResult:
        status = e.response.status_code
        if status == 401 or status == 403:
            category = "provider_auth_error"
            msg = "即梦 API 认证失败，请检查 Key"
        elif status == 429:
            category = "provider_rate_limited"
            msg = "即梦 API 频率限制"
        else:
            category = "provider_unknown_error"
            msg = f"即梦 HTTP {status}: {e.response.text[:200]}"
        return ImageGenerationResult(
            success=False, provider=self.provider_name,
            error_category=category, error_message=msg
        )
