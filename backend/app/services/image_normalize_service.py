"""
图片标准化服务。
将 AI 生成的图片统一为指定尺寸、格式和质量。
- 等比缩放 + 居中填充（contain，默认）
- 铺满裁剪（crop）
- jpg/png/webp 格式转换
- 不拉伸变形
"""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image

from app.core.config import settings

ALLOWED_FORMATS = {"jpg", "jpeg", "png", "webp"}


class NormalizeResult:
    def __init__(self, success: bool, output_path: str = "",
                 width: int = 0, height: int = 0, fmt: str = "",
                 error: str = ""):
        self.success = success
        self.output_path = output_path
        self.width = width
        self.height = height
        self.format = fmt
        self.error = error


def normalize_image(
    input_path: str,
    output_dir: str,
    target_width: int | None = None,
    target_height: int | None = None,
    output_format: str | None = None,
    output_quality: int | None = None,
    resize_mode: str | None = None,
    background_color: str | None = None,
) -> NormalizeResult:
    """
    标准化一张图片。
    """
    target_width = target_width or settings.DEFAULT_WIDTH
    target_height = target_height or settings.DEFAULT_HEIGHT
    output_format = (output_format or settings.DEFAULT_OUTPUT_FORMAT).lower()
    output_quality = output_quality or settings.DEFAULT_JPEG_QUALITY
    resize_mode = resize_mode or settings.DEFAULT_RESIZE_MODE
    bg_color_name = background_color or settings.DEFAULT_BACKGROUND_COLOR

    if output_format not in ALLOWED_FORMATS:
        return NormalizeResult(success=False, error=f"不支持的格式：{output_format}")

    try:
        img = Image.open(input_path)
    except Exception:
        return NormalizeResult(success=False, error="无法打开图片文件")

    # RGBA → RGB（非 PNG 格式需要铺底）
    if output_format in ("jpg", "jpeg") and img.mode in ("RGBA", "P", "LA"):
        bg = _color_to_rgb(bg_color_name)
        rgb = Image.new("RGB", img.size, bg)
        if img.mode == "RGBA":
            rgb.paste(img, mask=img.split()[3])
        else:
            rgb.paste(img.convert("RGBA"), mask=img.convert("RGBA").split()[3])
        img = rgb
    elif img.mode == "P":
        img = img.convert("RGBA" if output_format == "png" else "RGB")
    elif img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")

    # 缩放到目标尺寸
    img = _resize_to_target(img, target_width, target_height, resize_mode, bg_color_name)

    # 保存
    os.makedirs(output_dir, exist_ok=True)
    base = Path(input_path).stem
    ext = _format_ext(output_format)
    output_path = os.path.join(output_dir, f"{base}_normalized{ext}")

    save_kwargs = {}
    pil_format = output_format.upper()
    if pil_format in ("JPG", "JPEG"):
        pil_format = "JPEG"
        save_kwargs["quality"] = output_quality
    elif pil_format == "WEBP":
        save_kwargs["quality"] = output_quality
    elif pil_format == "PNG":
        save_kwargs["compress_level"] = settings.PNG_COMPRESSION_LEVEL

    img.save(output_path, format=pil_format, **save_kwargs)

    return NormalizeResult(
        success=True, output_path=output_path,
        width=target_width, height=target_height, fmt=output_format,
    )


def _resize_to_target(
    img: Image.Image,
    target_w: int,
    target_h: int,
    mode: str,
    bg_color_name: str,
) -> Image.Image:
    """将图片缩放到目标尺寸，不拉伸变形。"""
    if mode == "contain":
        return _resize_contain(img, target_w, target_h, bg_color_name)
    else:
        return _resize_crop(img, target_w, target_h)


def _resize_contain(img: Image.Image, tw: int, th: int, bg_name: str) -> Image.Image:
    """等比缩放 + 居中填充。完整保留内容，不足部分填背景色。"""
    w, h = img.size
    ratio = min(tw / w, th / h)
    new_w = max(1, int(w * ratio))
    new_h = max(1, int(h * ratio))
    resized = img.resize((new_w, new_h), Image.LANCZOS)

    bg_color = _color_to_rgb(bg_name)
    canvas = Image.new("RGB" if resized.mode != "RGBA" else "RGBA",
                       (tw, th), bg_color)
    paste_x = (tw - new_w) // 2
    paste_y = (th - new_h) // 2

    if resized.mode == "RGBA":
        canvas.paste(resized, (paste_x, paste_y), resized)
    else:
        canvas.paste(resized, (paste_x, paste_y))

    return canvas


def _resize_crop(img: Image.Image, tw: int, th: int) -> Image.Image:
    """铺满目标尺寸，居中裁剪。"""
    w, h = img.size
    ratio = max(tw / w, th / h)
    new_w = max(1, int(w * ratio))
    new_h = max(1, int(h * ratio))
    resized = img.resize((new_w, new_h), Image.LANCZOS)

    left = (new_w - tw) // 2
    top = (new_h - th) // 2
    return resized.crop((left, top, left + tw, top + th))


def _color_to_rgb(name: str) -> tuple[int, int, int]:
    colors = {
        "white": (255, 255, 255),
        "black": (0, 0, 0),
        "gray": (128, 128, 128),
        "grey": (128, 128, 128),
    }
    return colors.get(name.lower(), (255, 255, 255))


def _format_ext(fmt: str) -> str:
    if fmt in ("jpg", "jpeg"):
        return ".jpg"
    return f".{fmt}"
