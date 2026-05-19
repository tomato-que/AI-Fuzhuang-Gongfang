"""
图片预处理服务。

上传后、生图前对图片做以下处理：
  - EXIF 方向修复（手机拍照横竖问题）
  - RGBA → RGB 转换（透明通道铺白底）
  - 坏图检测（截断或损坏的文件）
  - 大图自动等比缩小
  - 格式统一（不支持格式转为 PNG）

目标：给 AI Provider 提供干净的、尺寸可控的输入图片。
"""

from __future__ import annotations

import os
import io
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings


class ImagePreprocessError(Exception):
    """图片预处理异常，附带新手能看懂的错误信息。"""
    pass


class ImagePreprocessResult:
    """预处理结果。"""

    def __init__(
        self,
        success: bool,
        input_path: str = "",
        output_path: str = "",
        original_size: tuple[int, int] | None = None,
        processed_size: tuple[int, int] | None = None,
        original_format: str = "",
        error_message: str = "",
    ):
        self.success = success
        self.input_path = input_path
        self.output_path = output_path
        self.original_size = original_size or (0, 0)
        self.processed_size = processed_size or (0, 0)
        self.original_format = original_format
        self.error_message = error_message


def preprocess_image(
    input_path: str,
    output_dir: str | None = None,
    max_long_side: int | None = None,
    max_total_pixels: int | None = None,
    max_file_size_mb: int | None = None,
) -> ImagePreprocessResult:
    """
    预处理一张图片。

    参数：
        input_path: 输入图片路径
        output_dir: 输出目录（默认在 input_path 同级目录创建 processed/）
        max_long_side: 长边最大像素（默认从 settings 读取）
        max_total_pixels: 最大总像素数（默认从 settings 读取）
        max_file_size_mb: 最大文件大小 MB（默认从 settings 读取）

    返回：
        ImagePreprocessResult
    """
    max_long_side = max_long_side or settings.MAX_INPUT_LONG_SIDE
    max_total_pixels = max_total_pixels or settings.MAX_INPUT_TOTAL_PIXELS
    max_file_size_mb = max_file_size_mb or settings.MAX_UPLOAD_SIZE_MB

    # 1. 检查文件是否存在
    if not os.path.exists(input_path):
        return ImagePreprocessResult(
            success=False,
            input_path=input_path,
            error_message=f"图片文件不存在: {input_path}",
        )

    # 2. 检查文件大小
    file_size = os.path.getsize(input_path)
    max_bytes = max_file_size_mb * 1024 * 1024
    if file_size > max_bytes:
        return ImagePreprocessResult(
            success=False,
            input_path=input_path,
            error_message=(
                f"图片文件过大（{file_size / 1024 / 1024:.1f}MB），"
                f"系统限制最大 {max_file_size_mb}MB。"
                f"请用图片工具缩小后再上传。"
            ),
        )

    # 3. 尝试打开图片
    try:
        img = Image.open(input_path)
    except UnidentifiedImageError:
        return ImagePreprocessResult(
            success=False,
            input_path=input_path,
            error_message="图片文件可能已损坏，无法打开。请用图片工具重新导出为 jpg 或 png 后再上传。",
        )
    except Exception as e:
        return ImagePreprocessResult(
            success=False,
            input_path=input_path,
            error_message=f"图片文件可能已损坏，无法读取：{str(e)[:100]}",
        )

    # 4. 坏图检测（验证图片完整性）
    try:
        img.verify()
    except Exception:
        return ImagePreprocessResult(
            success=False,
            input_path=input_path,
            error_message="图片文件可能已损坏（验证失败）。请重新导出后上传。",
        )

    # 5. 重新打开（verify() 后需要重新加载）
    try:
        img = Image.open(input_path)
    except Exception:
        return ImagePreprocessResult(
            success=False,
            input_path=input_path,
            error_message="图片文件可能已损坏，无法二次打开。请重新导出后上传。",
        )

    original_size = img.size
    original_format = img.format or "UNKNOWN"

    # 6. EXIF 方向修复
    # 手机拍照或某些软件导出的图片带有 EXIF 旋转信息
    # ImageOps.exif_transpose 会自动根据 EXIF Orientation 旋转图片
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        # EXIF 修复失败不阻断流程，可能是图片没有 EXIF 数据
        pass

    # 7. RGBA / P 模式 → RGB
    # AI 模型通常需要 RGB 输入，透明通道需要填充背景色
    if img.mode == "RGBA":
        background = _color_to_rgb(settings.DEFAULT_BACKGROUND_COLOR)
        rgb_img = Image.new("RGB", img.size, background)
        rgb_img.paste(img, mask=img.split()[3])  # 用 alpha 通道做遮罩
        img = rgb_img
    elif img.mode == "P":
        img = img.convert("RGBA")
        background = _color_to_rgb(settings.DEFAULT_BACKGROUND_COLOR)
        rgb_img = Image.new("RGB", img.size, background)
        rgb_img.paste(img, mask=img.split()[3])
        img = rgb_img
    elif img.mode == "L":
        img = img.convert("RGB")
    elif img.mode == "CMYK":
        img = img.convert("RGB")
    elif img.mode not in ("RGB",):
        img = img.convert("RGB")

    # 8. 大图等比缩小
    img = _resize_if_needed(img, max_long_side, max_total_pixels)

    processed_size = img.size

    # 9. 保存处理后的图片
    if output_dir is None:
        output_dir = os.path.join(
            os.path.dirname(input_path) or ".", "processed"
        )
    os.makedirs(output_dir, exist_ok=True)

    # 文件名
    base_name = Path(input_path).stem
    output_path = os.path.join(output_dir, f"{base_name}_processed.png")
    img.save(output_path, format="PNG")

    return ImagePreprocessResult(
        success=True,
        input_path=input_path,
        output_path=output_path,
        original_size=original_size,
        processed_size=processed_size,
        original_format=original_format,
    )


def _resize_if_needed(
    img: Image.Image,
    max_long_side: int,
    max_total_pixels: int,
) -> Image.Image:
    """
    如果图片超过限制，等比缩小。
    - 不会拉伸变形
    - 长边优先限制
    - 总像素也限制
    """
    w, h = img.size
    long_side = max(w, h)
    total_pixels = w * h

    # 都不超限，直接返回
    if long_side <= max_long_side and total_pixels <= max_total_pixels:
        return img

    # 计算缩放比例
    ratio_long = max_long_side / long_side if long_side > max_long_side else 1.0
    ratio_pixel = (max_total_pixels / total_pixels) ** 0.5 if total_pixels > max_total_pixels else 1.0
    ratio = min(ratio_long, ratio_pixel)

    new_w = max(1, int(w * ratio))
    new_h = max(1, int(h * ratio))

    return img.resize((new_w, new_h), Image.LANCZOS)


def _color_to_rgb(name: str) -> tuple[int, int, int]:
    """颜色名称转 RGB 元组。"""
    colors = {
        "white": (255, 255, 255),
        "black": (0, 0, 0),
        "gray": (128, 128, 128),
        "grey": (128, 128, 128),
    }
    return colors.get(name.lower(), (255, 255, 255))


def preprocess_from_bytes(
    file_bytes: bytes,
    output_dir: str,
    filename: str = "input",
) -> ImagePreprocessResult:
    """
    从内存中处理图片（用于 API 上传后直接预处理）。
    先将 bytes 存为临时文件，再调用 preprocess_image。
    """
    tmp_path = os.path.join(output_dir, f"{filename}_raw_tmp.bin")
    try:
        with open(tmp_path, "wb") as f:
            f.write(file_bytes)
        return preprocess_image(tmp_path, output_dir=output_dir)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
