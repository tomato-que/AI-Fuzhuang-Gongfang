"""
统一响应格式 Schema。

所有 API 成功响应格式：
{
  "success": true,
  "data": {}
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
from typing import Generic, TypeVar, Optional
from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorDetail(BaseModel):
    """错误详情"""
    code: str = Field(..., description="错误代码")
    message: str = Field(..., description="用户可读的错误信息")
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="请求追踪 ID")


class ErrorResponse(BaseModel):
    """错误响应"""
    success: bool = Field(default=False, description="请求是否成功")
    error: ErrorDetail = Field(..., description="错误详情")


class SuccessResponse(BaseModel, Generic[T]):
    """成功响应"""
    success: bool = Field(default=True, description="请求是否成功")
    data: T = Field(..., description="响应数据")


# 常用错误代码
class ErrorCode:
    # 认证相关
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    INVALID_TOKEN = "INVALID_TOKEN"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"
    ACCOUNT_DISABLED = "ACCOUNT_DISABLED"

    # 输入校验
    INVALID_INPUT = "INVALID_INPUT"
    MISSING_FIELD = "MISSING_FIELD"
    INVALID_FORMAT = "INVALID_FORMAT"

    # 文件相关
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    UNSUPPORTED_FILE_TYPE = "UNSUPPORTED_FILE_TYPE"
    FILE_CORRUPTED = "FILE_CORRUPTED"
    FILE_NOT_FOUND = "FILE_NOT_FOUND"

    # 资源相关
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    RESOURCE_ALREADY_EXISTS = "RESOURCE_ALREADY_EXISTS"
    RESOURCE_CONFLICT = "RESOURCE_CONFLICT"

    # 权限相关
    PERMISSION_DENIED = "PERMISSION_DENIED"
    OWNERSHIP_REQUIRED = "OWNERSHIP_REQUIRED"

    # 业务逻辑
    INVALID_STATUS = "INVALID_STATUS"
    OPERATION_NOT_ALLOWED = "OPERATION_NOT_ALLOWED"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    DUPLICATE_REQUEST = "DUPLICATE_REQUEST"

    # 合规相关
    CONTENT_REJECTED = "CONTENT_REJECTED"
    COMPLIANCE_VIOLATION = "COMPLIANCE_VIOLATION"

    # 系统错误
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    TIMEOUT = "TIMEOUT"


def create_error_response(code: str, message: str, request_id: Optional[str] = None) -> dict:
    """创建错误响应字典"""
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
            "request_id": request_id or str(uuid.uuid4())
        }
    }


def create_success_response(data: any) -> dict:
    """创建成功响应字典"""
    return {
        "success": True,
        "data": data
    }
