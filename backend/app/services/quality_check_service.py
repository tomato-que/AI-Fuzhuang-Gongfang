"""
质量检查服务。

检查生成结果的质量：
- 文件是否存在
- 文件是否可打开
- 尺寸是否正确
- 文件大小是否合理
"""

import os
from typing import Tuple, Optional
from PIL import Image


class QualityCheckService:
    """质量检查服务"""

    def check_image_file(
        self,
        file_path: str,
        expected_width: Optional[int] = None,
        expected_height: Optional[int] = None,
        min_file_size: int = 1024,  # 1KB
        max_file_size: int = 50 * 1024 * 1024,  # 50MB
    ) -> Tuple[bool, Optional[str], Optional[dict]]:
        """
        检查图片文件质量。

        Args:
            file_path: 文件路径
            expected_width: 期望宽度
            expected_height: 期望高度
            min_file_size: 最小文件大小（字节）
            max_file_size: 最大文件大小（字节）

        Returns:
            (is_valid, error_message, metadata)
            - is_valid: True 表示通过，False 表示失败
            - error_message: 错误信息，通过时为 None
            - metadata: 图片元数据（宽、高、格式等），失败时为 None
        """
        # 检查文件是否存在
        if not os.path.exists(file_path):
            return False, f"文件不存在：{file_path}", None

        # 检查文件大小
        file_size = os.path.getsize(file_path)
        if file_size < min_file_size:
            return False, f"文件过小：{file_size} 字节", None
        if file_size > max_file_size:
            return False, f"文件过大：{file_size} 字节", None

        # 尝试打开图片
        try:
            with Image.open(file_path) as img:
                width, height = img.size
                format_name = img.format
                mode = img.mode

                # 检查尺寸
                if expected_width and width != expected_width:
                    return False, f"宽度不匹配：期望 {expected_width}，实际 {width}", None
                if expected_height and height != expected_height:
                    return False, f"高度不匹配：期望 {expected_height}，实际 {height}", None

                # 检查图片是否损坏
                img.verify()

                metadata = {
                    "width": width,
                    "height": height,
                    "format": format_name,
                    "mode": mode,
                    "file_size": file_size,
                }

                return True, None, metadata

        except Exception as e:
            return False, f"图片文件损坏或无法打开：{str(e)}", None

    def check_video_file(
        self,
        file_path: str,
        expected_duration: Optional[float] = None,
        expected_width: Optional[int] = None,
        expected_height: Optional[int] = None,
        min_file_size: int = 10 * 1024,  # 10KB
        max_file_size: int = 500 * 1024 * 1024,  # 500MB
    ) -> Tuple[bool, Optional[str], Optional[dict]]:
        """
        检查视频文件质量。

        Args:
            file_path: 文件路径
            expected_duration: 期望时长（秒）
            expected_width: 期望宽度
            expected_height: 期望高度
            min_file_size: 最小文件大小（字节）
            max_file_size: 最大文件大小（字节）

        Returns:
            (is_valid, error_message, metadata)
        """
        # 检查文件是否存在
        if not os.path.exists(file_path):
            return False, f"文件不存在：{file_path}", None

        # 检查文件后缀
        if not file_path.lower().endswith(('.mp4', '.mov', '.avi', '.mkv')):
            return False, f"不支持的视频格式：{file_path}", None

        # 检查文件大小
        file_size = os.path.getsize(file_path)
        if file_size < min_file_size:
            return False, f"文件过小：{file_size} 字节", None
        if file_size > max_file_size:
            return False, f"文件过大：{file_size} 字节", None

        # 尝试读取视频元数据（需要 ffmpeg 或 opencv）
        # 第一阶段简化处理，只检查文件存在和大小
        metadata = {
            "file_size": file_size,
            "format": os.path.splitext(file_path)[1][1:],
        }

        # TODO: 使用 ffprobe 或 opencv 读取视频元数据
        # 暂时返回基础检查结果
        return True, None, metadata

    def check_output_count(
        self,
        output_files: list[str],
        expected_count: int
    ) -> Tuple[bool, Optional[str]]:
        """
        检查输出文件数量。

        Args:
            output_files: 输出文件列表
            expected_count: 期望数量

        Returns:
            (is_valid, error_message)
        """
        actual_count = len(output_files)
        if actual_count != expected_count:
            return False, f"输出数量不匹配：期望 {expected_count}，实际 {actual_count}"

        return True, None


# 全局单例
quality_check_service = QualityCheckService()
