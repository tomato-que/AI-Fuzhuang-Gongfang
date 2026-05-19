"""
导出下载接口。
GET /api/exports/{export_key}/download
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.api.deps import require_operator_or_admin
from app.utils.minio_client import get_minio_client
from app.core.config import settings

router = APIRouter(prefix="/api/exports", tags=["exports"])


@router.get("/{export_key}/download")
def download_export(export_key: str, _user=Depends(require_operator_or_admin)):
    """
    下载导出文件（zip）。
    export_key 格式：exports/batch_xxx_20260516_120000.zip
    """
    client = get_minio_client()
    try:
        # 检查对象是否存在
        client.stat_object(settings.MINIO_EXPORT_BUCKET, export_key)
    except Exception:
        raise HTTPException(404, "导出文件不存在或已过期")

    # 流式下载
    try:
        response = client.get_object(settings.MINIO_EXPORT_BUCKET, export_key)
        return StreamingResponse(
            response.stream(65536),
            media_type="application/zip",
            headers={
                "Content-Disposition": f"attachment; filename={export_key.split('/')[-1]}",
                "Content-Length": str(response.getheader("Content-Length", 0)),
            },
        )
    except Exception as e:
        raise HTTPException(500, f"下载失败：{str(e)[:200]}")
