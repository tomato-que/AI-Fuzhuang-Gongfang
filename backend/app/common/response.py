"""
统一响应格式。

所有 API 成功响应格式：
{
  "success": true,
  "data": {...}
}

所有 API 错误响应格式：
{
  "success": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "用户可读的错误信息",
    "request_id": "uuid"
  }
}
"""

import uuid
from typing import Any, Optional
from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """错误详情"""
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    """错误响应"""
    success: bool = False
    error: ErrorDetail


class SuccessResponse(BaseModel):
    """成功响应"""
    success: bool = True
    data: Any


def success_response(data: Any) -> dict:
    """生成成功响应"""
    return {
        "success": True,
        "data": data
    }


def error_response(
    code: str,
    message: str,
    request_id: Optional[str] = None
) -> dict:
    """生成错误响应"""
    if request_id is None:
        request_id = str(uuid.uuid4())

    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id
        }
    }
