"""
模特视频 Mock Provider。

用于测试和开发，生成占位视频和封面。
"""

import os
import uuid
from PIL import Image, ImageDraw, ImageFont

from app.providers.video.base import (
    BaseVideoProvider,
    VideoProviderRequest,
    VideoProviderResult
)


class MockVideoProvider(BaseVideoProvider):
    """Mock 模特视频 Provider"""

    def generate(self, request: VideoProviderRequest) -> VideoProviderResult:
        """
        生成 Mock 视频和封面。

        创建一个占位视频文件（实际是空文件）和封面图片。
        """
        try:
            output_dir = os.path.dirname(request.input_image_path)
            if not output_dir:
                output_dir = "."

            # 生成视频文件（占位）
            video_filename = f"video_{uuid.uuid4().hex}.mp4"
            video_path = os.path.join(output_dir, video_filename)

            # 创建一个小的占位视频文件
            # 实际应该使用 ffmpeg 生成真实视频，这里简化处理
            with open(video_path, "wb") as f:
                # 写入一些占位数据
                f.write(b"MOCK_VIDEO_FILE")

            # 生成封面图片
            cover_filename = f"cover_{uuid.uuid4().hex}.jpg"
            cover_path = os.path.join(output_dir, cover_filename)

            img = Image.new('RGB', (request.width, request.height), color=(220, 220, 220))
            draw = ImageDraw.Draw(img)

            text = f"Video Cover\n{request.width}x{request.height}\n{request.duration_seconds}s @ {request.fps}fps"
            try:
                font = ImageFont.truetype("arial.ttf", 36)
            except:
                font = ImageFont.load_default()

            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            x = (request.width - text_width) // 2
            y = (request.height - text_height) // 2

            draw.text((x, y), text, fill=(80, 80, 80), font=font)
            img.save(cover_path, "JPEG", quality=92)

            return VideoProviderResult(
                success=True,
                output_video_path=video_path,
                cover_image_path=cover_path,
                provider_job_id=f"mock_video_{uuid.uuid4().hex}",
                raw_metadata={
                    "provider": "mock",
                    "duration_seconds": request.duration_seconds,
                    "fps": request.fps
                }
            )

        except Exception as e:
            return VideoProviderResult(
                success=False,
                error_code="MOCK_VIDEO_ERROR",
                error_message=str(e)
            )
