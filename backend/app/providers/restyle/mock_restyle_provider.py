"""
智能改款 Mock Provider。

用于测试和开发，生成占位图片。
"""

import os
import uuid
from PIL import Image, ImageDraw, ImageFont

from app.providers.restyle.base import (
    BaseRestyleProvider,
    RestyleProviderRequest,
    RestyleProviderResult
)


class MockRestyleProvider(BaseRestyleProvider):
    """Mock 智能改款 Provider"""

    def generate(self, request: RestyleProviderRequest) -> RestyleProviderResult:
        """
        生成 Mock 改款图片。

        创建指定数量的占位图片，每张图片显示索引号。
        """
        try:
            output_paths = []

            # 确保输出目录存在
            output_dir = os.path.dirname(request.input_image_path)
            if not output_dir:
                output_dir = "."

            # 生成指定数量的图片
            for i in range(request.output_count):
                # 创建图片
                img = Image.new('RGB', (request.width, request.height), color=(240, 240, 240))
                draw = ImageDraw.Draw(img)

                # 绘制文本
                text = f"Restyle Result #{i+1}\n{request.width}x{request.height}"
                try:
                    # 尝试使用系统字体
                    font = ImageFont.truetype("arial.ttf", 40)
                except:
                    # 如果没有字体，使用默认字体
                    font = ImageFont.load_default()

                # 计算文本位置（居中）
                bbox = draw.textbbox((0, 0), text, font=font)
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]
                x = (request.width - text_width) // 2
                y = (request.height - text_height) // 2

                draw.text((x, y), text, fill=(100, 100, 100), font=font)

                # 保存图片
                output_filename = f"restyle_{uuid.uuid4().hex}_{i}.jpg"
                output_path = os.path.join(output_dir, output_filename)
                img.save(output_path, "JPEG", quality=92)
                output_paths.append(output_path)

            return RestyleProviderResult(
                success=True,
                output_paths=output_paths,
                provider_job_id=f"mock_restyle_{uuid.uuid4().hex}",
                raw_metadata={
                    "provider": "mock",
                    "output_count": len(output_paths)
                }
            )

        except Exception as e:
            return RestyleProviderResult(
                success=False,
                error_code="MOCK_RESTYLE_ERROR",
                error_message=str(e)
            )
