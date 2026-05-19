"""
资源管理接口：上传图片到 MinIO。
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.utils.minio_client import get_minio_client, upload_file, get_presigned_url
from app.schemas.asset import UploadResponse
from app.api.deps import require_operator_or_admin

router = APIRouter(prefix="/api/assets", tags=["assets"])

# 允许的图片类型
ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}

# 允许的文件后缀
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _validate_image(filename: str, content_type: str | None, file_size: int):
    """校验上传文件是否合法。"""
    # 检查 MIME 类型
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的图片格式：{content_type}。仅支持 jpg、png、webp",
        )

    # 检查文件后缀
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的文件后缀：{ext}。仅支持 jpg、png、webp",
        )

    # 检查文件大小
    max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_size > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件过大：{file_size / 1024 / 1024:.1f}MB。"
                   f"单张图片最大 {settings.MAX_UPLOAD_SIZE_MB}MB",
        )


def _safe_filename(original_filename: str) -> str:
    """生成安全的 UUID 文件名，保留原始后缀，防止路径穿越。"""
    ext = Path(original_filename).suffix.lower()
    # 只保留合法后缀
    if ext not in ALLOWED_EXTENSIONS:
        ext = ".jpg"
    return f"{uuid.uuid4().hex}{ext}"


@router.post("/upload", response_model=UploadResponse)
async def upload_asset(
    file: UploadFile = File(...),
    _current_user = Depends(require_operator_or_admin),
):
    """
    上传一张衣服图片到 MinIO。
    - 校验类型、后缀、大小
    - 用 UUID 重命名，防止覆盖和路径穿越
    - 返回 object_key 和预签名 URL
    """
    # 读取文件内容
    contents = await file.read()
    file_size = len(contents)

    # 校验
    _validate_image(file.filename or "unknown", file.content_type, file_size)

    # 生成安全文件名
    safe_name = _safe_filename(file.filename or "image.jpg")
    object_key = f"{settings.MINIO_RAW_BUCKET}/{safe_name}"

    # 保存到临时文件
    tmp_dir = os.path.join(os.path.dirname(__file__), "..", "..", "tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_path = os.path.join(tmp_dir, safe_name)

    try:
        with open(tmp_path, "wb") as f:
            f.write(contents)

        # 上传到 MinIO
        content_type = file.content_type or "application/octet-stream"
        upload_file(
            bucket=settings.MINIO_RAW_BUCKET,
            object_key=safe_name,
            file_path=tmp_path,
            content_type=content_type,
        )

        # 生成预签名 URL
        url = get_presigned_url(settings.MINIO_RAW_BUCKET, safe_name)

        return UploadResponse(
            object_key=safe_name,
            filename=file.filename or safe_name,
            content_type=content_type,
            size=file_size,
            url=url,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"图片上传失败：{str(e)}",
        )
    finally:
        # 清理临时文件
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
