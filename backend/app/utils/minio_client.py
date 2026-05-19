"""
MinIO 客户端单例。
启动时自动创建所需 bucket。
"""

from __future__ import annotations

from datetime import timedelta

from minio import Minio
from minio.error import S3Error

from app.core.config import settings

_minio_client: Minio | None = None


def get_minio_client() -> Minio:
    """获取 MinIO 客户端单例。"""
    global _minio_client
    if _minio_client is None:
        _minio_client = Minio(
            endpoint=settings.MINIO_ENDPOINT.replace("http://", "").replace("https://", ""),
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=settings.MINIO_SECURE,
        )
    return _minio_client


def init_buckets():
    """创建所有需要的 bucket（不存在时自动创建）。"""
    client = get_minio_client()
    buckets = [
        settings.MINIO_RAW_BUCKET,
        settings.MINIO_PROCESSED_BUCKET,
        settings.MINIO_GENERATED_BUCKET,
        settings.MINIO_EXPORT_BUCKET,
    ]
    for bucket in buckets:
        found = client.bucket_exists(bucket)
        if not found:
            client.make_bucket(bucket)
            print(f"[MinIO] Bucket 已创建: {bucket}")
        else:
            print(f"[MinIO] Bucket 已存在: {bucket}")


def upload_file(
    bucket: str,
    object_key: str,
    file_path: str,
    content_type: str = "application/octet-stream",
) -> str:
    """上传本地文件到 MinIO，返回 object_key。"""
    client = get_minio_client()
    client.fput_object(
        bucket_name=bucket,
        object_name=object_key,
        file_path=file_path,
        content_type=content_type,
    )
    return object_key


def get_presigned_url(bucket: str, object_key: str, expires_seconds: int = 3600) -> str:
    """生成预签名下载 URL（有效期默认 1 小时）。"""
    client = get_minio_client()
    return client.presigned_get_object(
        bucket, object_key, expires=timedelta(seconds=expires_seconds)
    )


def download_file(bucket: str, object_key: str, local_path: str):
    """从 MinIO 下载文件到本地。"""
    client = get_minio_client()
    client.fget_object(bucket, object_key, local_path)
