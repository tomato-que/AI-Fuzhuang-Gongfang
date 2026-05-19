"""
用户端资产管理接口。

提供用户上传、查看、下载、删除自己的资产。
所有操作都必须校验用户所有权。
"""

import os
import uuid
import hashlib
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query
from fastapi.responses import StreamingResponse, RedirectResponse
from sqlalchemy.orm import Session
from PIL import Image, ImageOps

from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.models.asset import Asset
from app.api.user_deps import get_current_end_user
from app.schemas.asset import AssetResponse, AssetListResponse, AssetType, AssetSource
from app.schemas.response import create_success_response, create_error_response, ErrorCode
from app.utils.minio_client import upload_file, get_presigned_url, download_file

router = APIRouter(prefix="/api/user/assets", tags=["user-assets"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _validate_and_process_image(file_path: str) -> dict:
    """完整的图片安全处理"""
    try:
        img = Image.open(file_path)
        img.verify()
        img = Image.open(file_path)
        img = ImageOps.exif_transpose(img)
        if img.mode not in ('RGB', 'L'):
            img = img.convert('RGB')
        img.save(file_path, quality=95, optimize=True)
        return {"width": img.width, "height": img.height, "format": img.format or "JPEG", "mode": img.mode}
    except Exception as e:
        raise ValueError(f"图片文件损坏或格式不支持: {e}")


def _calculate_checksum(file_path: str) -> str:
    """计算文件 SHA256 校验和"""
    sha256 = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            sha256.update(chunk)
    return sha256.hexdigest()


def _safe_filename(original_filename: str) -> str:
    """生成安全的 UUID 文件名"""
    ext = Path(original_filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = ".jpg"
    return f"{uuid.uuid4().hex}{ext}"


@router.post("/upload")
async def upload_asset(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db)
):
    """用户上传图片资产"""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        return create_error_response(
            code=ErrorCode.UNSUPPORTED_FILE_TYPE,
            message=f"不支持的图片格式：{file.content_type}。仅支持 jpg、png、webp"
        )

    ext = Path(file.filename or "image.jpg").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return create_error_response(
            code=ErrorCode.UNSUPPORTED_FILE_TYPE,
            message=f"不支持的文件后缀：{ext}。仅支持 jpg、png、webp"
        )

    contents = await file.read()
    file_size = len(contents)

    max_size = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if file_size > max_size:
        return create_error_response(
            code=ErrorCode.FILE_TOO_LARGE,
            message=f"文件过大：{file_size / 1024 / 1024:.1f}MB。单张图片最大 {settings.MAX_UPLOAD_SIZE_MB}MB"
        )

    safe_name = _safe_filename(file.filename or "image.jpg")
    object_key = f"user_{current_user.id}/{safe_name}"

    tmp_dir = os.path.join(os.path.dirname(__file__), "..", "..", "tmp", "uploads")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_path = os.path.join(tmp_dir, safe_name)

    try:
        with open(tmp_path, "wb") as f:
            f.write(contents)

        try:
            img_info = _validate_and_process_image(tmp_path)
        except ValueError as e:
            return create_error_response(code=ErrorCode.FILE_CORRUPTED, message=str(e))

        checksum = _calculate_checksum(tmp_path)

        upload_file(
            settings.MINIO_RAW_BUCKET,
            object_key,
            tmp_path,
            file.content_type or "image/jpeg"
        )

        asset = Asset(
            user_id=current_user.id,
            asset_type=AssetType.RAW_IMAGE,
            bucket=settings.MINIO_RAW_BUCKET,
            object_key=object_key,
            filename=file.filename or safe_name,
            content_type=file.content_type or "image/jpeg",
            file_size=file_size,
            width=img_info["width"],
            height=img_info["height"],
            checksum=checksum,
            source=AssetSource.UPLOAD
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)

        preview_url = f"/api/user/assets/{asset.id}/preview"

        return create_success_response({
            "asset_id": asset.id,
            "filename": asset.filename,
            "content_type": asset.content_type,
            "file_size": asset.file_size,
            "width": asset.width,
            "height": asset.height,
            "preview_url": preview_url
        })

    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@router.get("")
async def list_assets(
    asset_type: Optional[str] = Query(None, description="资产类型过滤"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db)
):
    """获取当前用户的资产列表"""
    query = db.query(Asset).filter(
        Asset.user_id == current_user.id,
        Asset.is_deleted == False
    )

    if asset_type:
        query = query.filter(Asset.asset_type == asset_type)

    total = query.count()
    items = query.order_by(Asset.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    asset_list = []
    for asset in items:
        asset_list.append({
            "id": asset.id,
            "asset_type": asset.asset_type,
            "filename": asset.filename,
            "content_type": asset.content_type,
            "file_size": asset.file_size,
            "width": asset.width,
            "height": asset.height,
            "duration_seconds": asset.duration_seconds,
            "fps": asset.fps,
            "source": asset.source,
            "created_at": asset.created_at.isoformat(),
            "preview_url": f"/api/user/assets/{asset.id}/preview",
            "download_url": f"/api/user/assets/{asset.id}/download"
        })

    return create_success_response({
        "items": asset_list,
        "total": total,
        "page": page,
        "page_size": page_size
    })


@router.get("/{asset_id}/preview")
async def preview_asset(
    asset_id: str,
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db)
):
    """预览资产（返回预签名 URL 重定向）"""
    asset = db.query(Asset).filter(Asset.id == asset_id, Asset.is_deleted == False).first()
    if not asset:
        raise HTTPException(status_code=404, detail=create_error_response(
            code=ErrorCode.RESOURCE_NOT_FOUND, message="资产不存在"
        ))

    if asset.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail=create_error_response(
            code=ErrorCode.OWNERSHIP_REQUIRED, message="无权访问此资产"
        ))

    url = get_presigned_url(asset.bucket, asset.object_key, expires_seconds=300)
    return RedirectResponse(url=url)


@router.get("/{asset_id}/download")
async def download_asset(
    asset_id: str,
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db)
):
    """下载资产（返回预签名 URL 重定向）"""
    asset = db.query(Asset).filter(Asset.id == asset_id, Asset.is_deleted == False).first()
    if not asset:
        raise HTTPException(status_code=404, detail=create_error_response(
            code=ErrorCode.RESOURCE_NOT_FOUND, message="资产不存在"
        ))

    if asset.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail=create_error_response(
            code=ErrorCode.OWNERSHIP_REQUIRED, message="无权访问此资产"
        ))

    url = get_presigned_url(asset.bucket, asset.object_key, expires_seconds=300)
    return RedirectResponse(url=url)


@router.delete("/{asset_id}")
async def delete_asset(
    asset_id: str,
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db)
):
    """删除资产（软删除）"""
    asset = db.query(Asset).filter(Asset.id == asset_id, Asset.is_deleted == False).first()
    if not asset:
        raise HTTPException(status_code=404, detail=create_error_response(
            code=ErrorCode.RESOURCE_NOT_FOUND, message="资产不存在"
        ))

    if asset.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail=create_error_response(
            code=ErrorCode.OWNERSHIP_REQUIRED, message="无权删除此资产"
        ))

    asset.is_deleted = True
    db.commit()

    return create_success_response({"message": "资产已删除"})
