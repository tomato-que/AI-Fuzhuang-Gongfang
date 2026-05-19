"""
即梦 (Jimeng) 智能改款 Provider。
使用火山引擎即梦 API 的图生图能力实现服装改款。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import tempfile
import uuid
from datetime import datetime, timezone

import httpx

from app.providers.restyle.base import (
    BaseRestyleProvider,
    RestyleProviderRequest,
    RestyleProviderResult,
)
from app.core.config import settings


class JimengRestyleProvider(BaseRestyleProvider):
    """即梦图生图改款 Provider。"""

    def __init__(self, config: dict | None = None):
        super().__init__(config or {})
        self.api_key = self.config.get("api_key") or settings.JIMENG_API_KEY
        self.model = self.config.get("model") or settings.JIMENG_IMAGE_MODEL or "high_aes_general_v21"
        self.base_url = (
            self.config.get("base_url")
            or settings.JIMENG_IMAGE_BASE_URL
            or "https://visual.volcengineapi.com"
        )

    def generate(self, request: RestyleProviderRequest) -> RestyleProviderResult:
        if not self.api_key:
            return RestyleProviderResult(
                success=False,
                error_code="AUTH_ERROR",
                error_message="JIMENG_API_KEY 未配置（格式: access_key_id:secret_access_key）",
            )

        try:
            parts = self.api_key.split(":", 1)
            if len(parts) != 2:
                return RestyleProviderResult(
                    success=False,
                    error_code="AUTH_ERROR",
                    error_message="JIMENG_API_KEY 格式错误",
                )
            access_key, secret_key = parts

            # 读取输入图片
            with open(request.input_image_path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()

            output_paths = []

            for i in range(request.output_count):
                req_body = {
                    "req_key": self.model + "_i2i" if "_i2i" not in self.model else self.model,
                    "prompt": request.prompt,
                    "binary_data_base64": [img_b64],
                    "width": min(request.width, 2048),
                    "height": min(request.height, 2048),
                    "return_url": False,
                    "num": 1,
                    "strength": 0.6,
                }

                if request.negative_prompt:
                    req_body["negative_prompt"] = request.negative_prompt
                if request.seed:
                    req_body["seed"] = request.seed + i

                body_str = json.dumps(req_body)

                headers = self._sign_request(
                    access_key, secret_key,
                    method="POST", path="/",
                    query="Action=CVProcess&Version=2022-08-31",
                    body=body_str,
                )
                headers["Content-Type"] = "application/json"

                url = f"{self.base_url}/?Action=CVProcess&Version=2022-08-31"

                with httpx.Client(timeout=120) as client:
                    resp = client.post(url, headers=headers, content=body_str)
                    resp.raise_for_status()

                data = resp.json()

                if data.get("code") not in (10000, 0):
                    continue

                result_data = data.get("data", {})
                binary_list = result_data.get("binary_data_base64", [])
                if binary_list:
                    img_bytes = base64.b64decode(binary_list[0])
                elif result_data.get("image_urls"):
                    with httpx.Client(timeout=60) as client:
                        img_bytes = client.get(result_data["image_urls"][0]).content
                else:
                    continue

                output_path = os.path.join(
                    os.path.dirname(request.input_image_path),
                    f"restyle_jimeng_{uuid.uuid4().hex}_{i}.jpg"
                )
                with open(output_path, "wb") as f:
                    f.write(img_bytes)
                output_paths.append(output_path)

            if not output_paths:
                return RestyleProviderResult(
                    success=False,
                    error_code="NO_OUTPUT",
                    error_message="即梦未返回改款图片",
                )

            return RestyleProviderResult(
                success=True,
                output_paths=output_paths,
                provider_job_id=f"jimeng_restyle_{uuid.uuid4().hex}",
                raw_metadata={"model": self.model, "count": len(output_paths)},
            )

        except Exception as e:
            return RestyleProviderResult(
                success=False,
                error_code="JIMENG_ERROR",
                error_message=f"即梦改款异常: {str(e)[:400]}",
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
