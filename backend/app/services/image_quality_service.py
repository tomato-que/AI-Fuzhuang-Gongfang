"""
图片质量检查服务（基础版）。
检查 AI 生成图的基本质量指标。
后续可扩展 AI 视觉检测（服装颜色/版型/logo 比对等）。
"""

from __future__ import annotations

import os
from PIL import Image


class QualityResult:
    def __init__(self, passed: bool = True, score: float = 1.0, notes: str = ""):
        self.passed = passed
        self.score = score
        self.notes = notes

    def to_dict(self) -> dict:
        return {"passed": self.passed, "score": self.score, "notes": self.notes}


def check_image_quality(
    image_path: str,
    expected_width: int | None = None,
    expected_height: int | None = None,
    expected_format: str | None = None,
    min_file_size_bytes: int = 500,
    max_aspect_ratio_deviation: float = 3.0,
) -> QualityResult:
    """
    对生成图片做基础质量检查。
    返回 QualityResult，passed=False 不阻断流程，仅降低 score。

    检查项：
    1. 文件是否存在
    2. 能否正常打开
    3. 尺寸是否符合预期
    4. 格式是否符合预期
    5. 文件大小是否异常
    6. 是否为近似空白图
    """
    issues = []
    score = 1.0

    # 1. 文件存在
    if not os.path.exists(image_path):
        return QualityResult(passed=False, score=0.0, notes="图片文件不存在")

    file_size = os.path.getsize(image_path)

    # 2. 文件大小
    if file_size < min_file_size_bytes:
        issues.append(f"图片文件异常小（{file_size} bytes）")
        score -= 0.4

    # 3. 能否打开
    try:
        img = Image.open(image_path)
        img.verify()
    except Exception:
        return QualityResult(passed=False, score=0.1, notes="图片无法打开或已损坏")

    # 重新打开（verify 后需要）
    try:
        img = Image.open(image_path)
        w, h = img.size
    except Exception:
        return QualityResult(passed=False, score=0.1, notes="图片无法二次打开")

    # 4. 尺寸检查
    if expected_width and expected_height:
        if w != expected_width or h != expected_height:
            issues.append(f"图片尺寸不符：期望 {expected_width}x{expected_height}，实际 {w}x{h}")
            score -= 0.15

    # 5. 格式检查
    actual_format = (img.format or "").lower()
    if expected_format and actual_format != expected_format.lower():
        issues.append(f"图片格式不符：期望 {expected_format}，实际 {actual_format}")
        score -= 0.1

    # 6. 宽高比合理性
    if h > 0 and w > 0:
        aspect = max(w / h, h / w)
        if aspect > max_aspect_ratio_deviation:
            issues.append(f"图片宽高比异常（{aspect:.1f}:1）")
            score -= 0.15

    # 7. 近似空白检测（简单版：检查平均亮度方差）
    try:
        img_small = img.resize((100, 100))
        pixels = list(img_small.getdata())
        if img_small.mode in ("RGB", "RGBA"):
            r_vals = [p[0] for p in pixels]
            min_r, max_r = min(r_vals), max(r_vals)
            if max_r - min_r < 10:
                issues.append("图片近似纯色或空白")
                score -= 0.3
    except Exception:
        pass

    score = max(0.0, min(1.0, score))
    passed = score >= 0.5 and not any("无法打开" in i or "不存在" in i for i in issues)

    notes = "；".join(issues) if issues else "基础质量检查通过"

    return QualityResult(passed=passed, score=score, notes=notes)
