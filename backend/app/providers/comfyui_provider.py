"""
ComfyUI Provider（完整实现）。
- 文生图 / 图生图 双模式
- 自动上传输入图 / 替换参数 / 轮询结果
- 健康检查 / 队列状态 / WebSocket 存根
"""

from __future__ import annotations

import os
import io
import json
import time
import uuid
import random
import logging

import httpx
from PIL import Image

from app.providers.base import BaseImageProvider
from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult
from app.core.config import settings

logger = logging.getLogger(__name__)


class ComfyUIProvider(BaseImageProvider):
    """ComfyUI Provider — 完整实现。"""

    def __init__(self, config: dict | None = None):
        super().__init__("comfyui", config)
        self.base_url = (config or {}).get("base_url", settings.COMFYUI_BASE_URL)
        self.timeout = int((config or {}).get("timeout", settings.TASK_TIMEOUT_SECONDS))
        self.poll_interval = 2
        self.workflow_dir = os.path.join(
            os.path.dirname(__file__), "..", "..", "..", "comfy-workflows"
        )
        self.node_config = self._load_node_config()
        self._workflow_cache: dict[str, dict] = {}

    # ========== 健康检查 ==========

    def check_health(self) -> dict:
        """探测 ComfyUI 是否在线。"""
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.base_url}/system_stats")
                if resp.status_code == 200:
                    data = resp.json()
                    return {
                        "online": True,
                        "system_stats": data,
                        "base_url": self.base_url,
                    }
        except Exception:
            pass

        # 备选：尝试队列接口
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.base_url}/queue")
                if resp.status_code == 200:
                    return {"online": True, "queue_accessible": True, "base_url": self.base_url}
        except Exception:
            pass

        return {"online": False, "base_url": self.base_url,
                "hint": "请确认 ComfyUI 已启动并添加 --enable-cors-header"}

    def get_queue_status(self) -> dict:
        """查询当前队列状态。"""
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{self.base_url}/queue")
                return resp.json() if resp.status_code == 200 else {}
        except Exception:
            return {}

    # ========== 工作流加载 ==========

    def _load_node_config(self) -> dict:
        config_path = os.path.join(self.workflow_dir, "workflow_node_config.json")
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def _load_workflow(self, template_name: str) -> dict:
        if template_name in self._workflow_cache:
            base = self._workflow_cache[template_name]
        else:
            path = os.path.join(self.workflow_dir, f"{template_name}.json")
            if not os.path.exists(path):
                # 回退到默认 workflow
                alt = "menswear_img2img.json" if "img2img" in template_name else "menswear_basic.json"
                path = os.path.join(self.workflow_dir, alt)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    base = json.load(f)
            except FileNotFoundError:
                base = self._default_workflow()
            self._workflow_cache[template_name] = base

        return json.loads(json.dumps(base))

    def _default_workflow(self) -> dict:
        return {
            "1": {"inputs": {"ckpt_name": "sd_xl_base_1.0.safetensors"}, "class_type": "CheckpointLoaderSimple"},
            "2": {"inputs": {"text": "PROMPT_PLACEHOLDER", "clip": ["1", 1]}, "class_type": "CLIPTextEncode"},
            "3": {"inputs": {"text": "NEGATIVE_PLACEHOLDER", "clip": ["1", 1]}, "class_type": "CLIPTextEncode"},
            "4": {"inputs": {"width": 1200, "height": 1600, "batch_size": 1}, "class_type": "EmptyLatentImage"},
            "5": {"inputs": {"seed": 42, "steps": 25, "cfg": 7.5, "sampler_name": "dpmpp_2m", "scheduler": "karras",
                             "denoise": 1.0, "model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0],
                             "latent_image": ["4", 0]}, "class_type": "KSampler"},
            "6": {"inputs": {"samples": ["5", 0], "vae": ["1", 2]}, "class_type": "VAEDecode"},
            "7": {"inputs": {"filename_prefix": "menswear_", "images": ["6", 0]}, "class_type": "SaveImage"},
        }

    def _detect_workflow_type(self, workflow: dict) -> str:
        """自动检测 workflow 类型：t2i (文生图) 或 i2i (图生图)。"""
        for node in workflow.values():
            if node.get("class_type") == "LoadImage":
                return "i2i"
        return "t2i"

    def _get_node_id(self, purpose: str) -> str:
        defaults = {
            "checkpoint": "1", "positive_prompt": "2", "negative_prompt": "3",
            "load_image": "4", "latent": "5", "vae_encode": "6",
            "sampler": "7", "vae_decode": "8", "save_image": "9",
        }
        return self.node_config.get(purpose, defaults.get(purpose, "0"))

    # ========== 核心生成 ==========

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        try:
            # 0. 健康检查
            health = self.check_health()
            if not health.get("online"):
                return ImageGenerationResult(
                    success=False, provider="comfyui",
                    error_category="comfyui_offline",
                    error_message=f"无法连接 ComfyUI（{self.base_url}），请确保 ComfyUI 已启动",
                )

            # 1. 加载 workflow
            template = request.workflow_template or "menswear_basic"
            workflow = self._load_workflow(template)

            # 2. 上传输入图片
            input_filename: str | None = None
            if os.path.exists(request.input_image_path):
                input_filename = self._upload_image(request.input_image_path)

            # 3. 替换参数
            pos_id = self._get_node_id("positive_prompt")
            neg_id = self._get_node_id("negative_prompt")
            latent_id = self._get_node_id("latent")
            sampler_id = self._get_node_id("sampler")
            load_img_id = self._get_node_id("load_image")
            save_id = self._get_node_id("save_image")

            if pos_id in workflow:
                workflow[pos_id]["inputs"]["text"] = request.prompt or "high quality fashion photo"
            if neg_id in workflow:
                workflow[neg_id]["inputs"]["text"] = request.negative_prompt or "blurry, low quality, deformed"
            if latent_id in workflow and "width" in workflow[latent_id]["inputs"]:
                workflow[latent_id]["inputs"]["width"] = request.width
                workflow[latent_id]["inputs"]["height"] = request.height
            if sampler_id in workflow:
                workflow[sampler_id]["inputs"]["seed"] = request.seed or random.randint(1, 2**31)
                if "denoise" in workflow[sampler_id]["inputs"]:
                    wf_type = self._detect_workflow_type(workflow)
                    if wf_type == "i2i":
                        workflow[sampler_id]["inputs"]["denoise"] = float(
                            (request.extra_params or {}).get("denoise", 0.65)
                        )
            if load_img_id in workflow and input_filename:
                workflow[load_img_id]["inputs"]["image"] = input_filename
            if save_id in workflow:
                workflow[save_id]["inputs"]["filename_prefix"] = f"menswear_{request.task_id[:8]}"

            # 4. 提交
            with httpx.Client(timeout=30) as client:
                resp = client.post(f"{self.base_url}/prompt", json={"prompt": workflow})
                if resp.status_code != 200:
                    return ImageGenerationResult(
                        success=False, provider="comfyui",
                        error_category="comfyui_generation_error",
                        error_message=f"ComfyUI 提交失败 (HTTP {resp.status_code}): {resp.text[:200]}",
                    )
                prompt_data = resp.json()

            prompt_id = prompt_data.get("prompt_id")
            if not prompt_id:
                return ImageGenerationResult(
                    success=False, provider="comfyui",
                    error_category="comfyui_generation_error",
                    error_message="ComfyUI 未返回 prompt_id，请检查 workflow 是否合法",
                )

            # 5. 轮询
            output_image_filename = self._poll_until_done(prompt_id)

            if not output_image_filename:
                return ImageGenerationResult(
                    success=False, provider="comfyui",
                    error_category="comfyui_timeout",
                    error_message=f"ComfyUI 生成超时（{self.timeout}秒）。可能原因：显存不足、模型未加载、图片过大",
                )

            # 6. 下载输出图
            output_path = os.path.join(
                os.path.dirname(request.input_image_path) or os.path.join(
                    os.path.dirname(__file__), "..", "..", "tmp"
                ),
                f"{request.task_id}_output.{request.output_format}",
            )
            os.makedirs(os.path.dirname(output_path), exist_ok=True)

            img = self._download_output(output_image_filename, request.output_format, request.output_quality, output_path)

            return ImageGenerationResult(
                success=True, provider="comfyui",
                provider_task_id=prompt_id,
                local_output_path=output_path,
                output_width=img.width, output_height=img.height,
                output_format=request.output_format,
                model_name=request.model_name or template,
            )

        except httpx.ConnectError:
            return ImageGenerationResult(
                success=False, provider="comfyui",
                error_category="comfyui_offline",
                error_message=f"无法连接 ComfyUI（{self.base_url}），请确认 ComfyUI 已启动",
            )
        except httpx.TimeoutException:
            return ImageGenerationResult(
                success=False, provider="comfyui",
                error_category="comfyui_timeout",
                error_message="ComfyUI 请求超时，请检查网络或稍后重试",
            )
        except Exception as e:
            logger.exception("ComfyUI generation error")
            return ImageGenerationResult(
                success=False, provider="comfyui",
                error_category="comfyui_generation_error",
                error_message=f"ComfyUI 生成异常：{str(e)[:300]}",
            )

    # ========== 内部方法 ==========

    def _poll_until_done(self, prompt_id: str) -> str | None:
        """轮询 ComfyUI history 直到生成完成或超时。"""
        deadline = time.time() + self.timeout

        while time.time() < deadline:
            time.sleep(self.poll_interval)
            try:
                with httpx.Client(timeout=10) as client:
                    resp = client.get(f"{self.base_url}/history/{prompt_id}")

                if resp.status_code != 200:
                    continue

                hist = resp.json()
                entry = hist.get(prompt_id)
                if not entry:
                    continue

                # 检查是否有输出
                outputs = entry.get("outputs", {})
                save_id = self._get_node_id("save_image")
                save_out = outputs.get(save_id, {})
                if save_out.get("images"):
                    return save_out["images"][0]["filename"]

                # 遍历所有节点寻找 SaveImage 输出
                for node_id, node_out in outputs.items():
                    if node_out.get("images"):
                        return node_out["images"][0]["filename"]

            except Exception:
                continue

        return None

    def _download_output(self, filename: str, fmt: str, quality: int, output_path: str) -> Image.Image:
        """从 ComfyUI 下载输出图片，转换格式并保存。"""
        with httpx.Client(timeout=30) as client:
            resp = client.get(
                f"{self.base_url}/view",
                params={"filename": filename, "type": "output"},
            )
            resp.raise_for_status()

        img = Image.open(io.BytesIO(resp.content)).convert("RGB")
        save_kwargs = {}
        pil_fmt = fmt.upper()
        if pil_fmt in ("JPG", "JPEG"):
            pil_fmt = "JPEG"
            save_kwargs["quality"] = quality
        elif pil_fmt == "WEBP":
            save_kwargs["quality"] = quality

        img.save(output_path, format=pil_fmt, **save_kwargs)
        return img

    def _upload_image(self, image_path: str) -> str:
        """上传图片到 ComfyUI input 目录。"""
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"输入图片不存在: {image_path}")

        img = Image.open(image_path)
        name = f"menswear_input_{uuid.uuid4().hex[:8]}.png"
        buf = io.BytesIO()
        img.convert("RGB").save(buf, "PNG")
        buf.seek(0)

        with httpx.Client(timeout=30) as client:
            resp = client.post(
                f"{self.base_url}/upload/image",
                files={"image": (name, buf, "image/png")},
            )
            resp.raise_for_status()
        return name
