"""
ComfyUI 智能改款 Provider。
通过本地 ComfyUI 实例执行改款工作流。
"""

from __future__ import annotations

import json
import os
import tempfile
import time
import uuid

import httpx

from app.providers.restyle.base import BaseRestyleProvider, RestyleProviderRequest, RestyleProviderResult
from app.core.config import settings


class ComfyUIRestyleProvider(BaseRestyleProvider):
    """通过 ComfyUI 执行智能改款。"""

    def __init__(self, config: dict):
        super().__init__(config)
        self.base_url = config.get("base_url") or settings.COMFYUI_BASE_URL
        self.timeout = int(config.get("timeout", 300))

    def generate(self, request: RestyleProviderRequest) -> RestyleProviderResult:
        try:
            # 上传输入图片到 ComfyUI
            with open(request.input_image_path, "rb") as f:
                img_data = f.read()

            input_name = f"restyle_input_{uuid.uuid4().hex[:8]}.png"

            with httpx.Client(timeout=30) as client:
                resp = client.post(
                    f"{self.base_url}/upload/image",
                    files={"image": (input_name, img_data, "image/png")},
                    data={"overwrite": "true"},
                )
                resp.raise_for_status()

            # 构建工作流
            workflow = self._build_workflow(input_name, request)

            # 提交工作流
            with httpx.Client(timeout=30) as client:
                resp = client.post(
                    f"{self.base_url}/prompt",
                    json={"prompt": workflow, "client_id": uuid.uuid4().hex},
                )
                resp.raise_for_status()
                prompt_id = resp.json()["prompt_id"]

            # 轮询结果
            outputs = self._poll_outputs(prompt_id)
            if not outputs:
                return RestyleProviderResult(
                    success=False,
                    error_code="COMFYUI_TIMEOUT",
                    error_message="ComfyUI 工作流执行超时",
                )

            # 下载输出图片
            output_paths = []
            for img_info in outputs:
                filename = img_info["filename"]
                subfolder = img_info.get("subfolder", "")
                with httpx.Client(timeout=30) as client:
                    resp = client.get(
                        f"{self.base_url}/view",
                        params={"filename": filename, "subfolder": subfolder, "type": "output"},
                    )
                    resp.raise_for_status()

                tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                tmp.write(resp.content)
                tmp.close()
                output_paths.append(tmp.name)

            return RestyleProviderResult(
                success=True,
                output_paths=output_paths,
                provider_job_id=prompt_id,
            )

        except Exception as e:
            return RestyleProviderResult(
                success=False,
                error_code="COMFYUI_ERROR",
                error_message=str(e)[:500],
            )

    def _build_workflow(self, input_name: str, request: RestyleProviderRequest) -> dict:
        """构建 ComfyUI 改款工作流 JSON。"""
        if request.workflow_template:
            workflow = json.loads(request.workflow_template)
            return workflow

        # 默认 img2img 工作流
        return {
            "1": {
                "class_type": "LoadImage",
                "inputs": {"image": input_name},
            },
            "2": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": request.prompt,
                    "clip": ["4", 1],
                },
            },
            "3": {
                "class_type": "CLIPTextEncode",
                "inputs": {
                    "text": request.negative_prompt or "low quality, blurry",
                    "clip": ["4", 1],
                },
            },
            "4": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"},
            },
            "5": {
                "class_type": "KSampler",
                "inputs": {
                    "model": ["4", 0],
                    "positive": ["2", 0],
                    "negative": ["3", 0],
                    "latent_image": ["6", 0],
                    "seed": request.seed or 0,
                    "steps": 25,
                    "cfg": 7.0,
                    "sampler_name": "euler_ancestral",
                    "scheduler": "normal",
                    "denoise": 0.6,
                },
            },
            "6": {
                "class_type": "VAEEncode",
                "inputs": {
                    "pixels": ["1", 0],
                    "vae": ["4", 2],
                },
            },
            "7": {
                "class_type": "VAEDecode",
                "inputs": {
                    "samples": ["5", 0],
                    "vae": ["4", 2],
                },
            },
            "8": {
                "class_type": "SaveImage",
                "inputs": {
                    "images": ["7", 0],
                    "filename_prefix": "restyle",
                },
            },
        }

    def _poll_outputs(self, prompt_id: str) -> list[dict] | None:
        """轮询 ComfyUI 工作流输出。"""
        start = time.time()
        interval = 2

        with httpx.Client(timeout=10) as client:
            while time.time() - start < self.timeout:
                time.sleep(interval)
                try:
                    resp = client.get(f"{self.base_url}/history/{prompt_id}")
                    if resp.status_code != 200:
                        continue
                    history = resp.json()
                    if prompt_id not in history:
                        continue
                    outputs = history[prompt_id].get("outputs", {})
                    for node_id, node_output in outputs.items():
                        images = node_output.get("images", [])
                        if images:
                            return images
                except Exception:
                    pass
                interval = min(interval + 1, 8)

        return None
