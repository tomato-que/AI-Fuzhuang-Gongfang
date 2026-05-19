"""
Mock Provider：本地测试用，用 Pillow 生成纯色占位图。
不调用任何外部 AI 服务。
"""

from __future__ import annotations

import os
import random
import time
from PIL import Image, ImageDraw, ImageFont

from app.providers.base import BaseImageProvider
from app.schemas.provider import ImageGenerationRequest, ImageGenerationResult


class MockProvider(BaseImageProvider):
    """Mock Provider：生成带文字的纯色测试图，用于验证系统流程。"""

    def __init__(self, config: dict | None = None):
        super().__init__("mock", config)
        self._fake_success_rate = float(config.get("success_rate", 1.0) if config else 1.0)

    def generate_image(self, request: ImageGenerationRequest) -> ImageGenerationResult:
        """
        生成一张测试图片。
        - 图片为纯色背景 + 白色矩形（模拟衣服区域）+ 文字标注
        - 支持模拟失败，用于测试重试逻辑
        """
        # 模拟随机失败（用于测试失败重试）
        if random.random() > self._fake_success_rate:
            return ImageGenerationResult(
                success=False,
                provider="mock",
                provider_task_id=f"mock-{request.task_id}",
                error_category="provider_generation_error",
                error_message="MockProvider 模拟生成失败，请重试",
            )

        # 模拟生图耗时
        time.sleep(0.3)

        try:
            # 创建纯色背景
            bg_color = self._random_color()
            img = Image.new("RGB", (request.width, request.height), bg_color)

            draw = ImageDraw.Draw(img)

            # 画白色矩形模拟衣服区域
            margin_x = int(request.width * 0.15)
            margin_y = int(request.height * 0.10)
            draw.rectangle(
                [margin_x, margin_y, request.width - margin_x, request.height - margin_y],
                fill="white",
                outline="lightgray",
                width=3,
            )

            # 添加文字标注
            lines = [
                f"Mock Generated Image",
                f"Task: {request.task_id[:8]}...",
                f"SKU: {request.sku_id or 'N/A'}",
                f"Size: {request.width}x{request.height}",
                f"Format: {request.output_format}",
            ]
            y = request.height - 120
            for line in lines:
                draw.text((20, y), line, fill="black")
                y += 18

            # 保存
            output_dir = os.path.join(
                os.path.dirname(request.input_image_path) or ".",
                "mock_output",
            )
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(
                output_dir,
                f"{request.task_id}_{request.width}x{request.height}.{request.output_format}",
            )

            save_kwargs = {}
            if request.output_format.lower() in ("jpg", "jpeg"):
                save_kwargs["quality"] = request.output_quality
            elif request.output_format.lower() == "webp":
                save_kwargs["quality"] = request.output_quality

            # Pillow format mapping: jpg/jpeg -> JPEG
            save_format = request.output_format.upper()
            if save_format in ("JPG", "JPEG"):
                save_format = "JPEG"
            img.save(output_path, format=save_format, **save_kwargs)

            return ImageGenerationResult(
                success=True,
                provider="mock",
                provider_task_id=f"mock-{request.task_id}",
                local_output_path=output_path,
                model_name="mock-v1",
                provider_version="1.0.0",
                output_width=request.width,
                output_height=request.height,
                output_format=request.output_format,
            )

        except Exception as e:
            return ImageGenerationResult(
                success=False,
                provider="mock",
                provider_task_id=f"mock-{request.task_id}",
                error_category="provider_unknown_error",
                error_message=f"MockProvider 生成图片异常：{str(e)}",
            )

    @staticmethod
    def _random_color() -> tuple[int, int, int]:
        """生成随机浅色背景。"""
        return (
            random.randint(200, 240),
            random.randint(200, 240),
            random.randint(220, 250),
        )
