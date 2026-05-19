"""
统一异常处理器。

将所有异常转换为统一的错误响应格式。
"""

import uuid
import traceback
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError, OperationalError

from app.core.config import settings
from app.schemas.response import ErrorCode, create_error_response


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """处理输入校验错误"""
    errors = exc.errors()
    first_error = errors[0] if errors else {}

    # 提取第一个错误的字段和消息
    field = ".".join(str(loc) for loc in first_error.get("loc", []))
    msg = first_error.get("msg", "输入数据格式错误")

    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=create_error_response(
            code=ErrorCode.INVALID_INPUT,
            message=f"{field}: {msg}" if field else msg
        )
    )


async def integrity_error_handler(request: Request, exc: IntegrityError):
    """处理数据库完整性错误"""
    error_msg = str(exc.orig) if hasattr(exc, 'orig') else str(exc)

    # 判断是否为唯一约束冲突
    if "unique" in error_msg.lower() or "duplicate" in error_msg.lower():
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=create_error_response(
                code=ErrorCode.RESOURCE_ALREADY_EXISTS,
                message="资源已存在，请勿重复创建"
            )
        )

    # 判断是否为外键约束错误
    if "foreign key" in error_msg.lower():
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=create_error_response(
                code=ErrorCode.INVALID_INPUT,
                message="关联资源不存在"
            )
        )

    # 其他完整性错误
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=create_error_response(
            code=ErrorCode.INVALID_INPUT,
            message="数据完整性错误"
        )
    )


async def operational_error_handler(request: Request, exc: OperationalError):
    """处理数据库操作错误"""
    if settings.DEBUG:
        error_msg = str(exc)
    else:
        error_msg = "数据库操作失败，请稍后重试"

    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=create_error_response(
            code=ErrorCode.SERVICE_UNAVAILABLE,
            message=error_msg
        )
    )


async def generic_exception_handler(request: Request, exc: Exception):
    """处理所有未捕获的异常"""
    request_id = str(uuid.uuid4())

    # 记录详细错误日志
    print(f"[ERROR] request_id={request_id}")
    print(f"[ERROR] path={request.url.path}")
    print(f"[ERROR] method={request.method}")
    if settings.DEBUG:
        traceback.print_exc()

    # 返回通用错误响应
    if settings.DEBUG:
        error_msg = f"{type(exc).__name__}: {str(exc)}"
    else:
        error_msg = "服务器内部错误，请稍后重试"

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=create_error_response(
            code=ErrorCode.INTERNAL_ERROR,
            message=error_msg,
            request_id=request_id
        )
    )


def register_exception_handlers(app):
    """注册所有异常处理器"""
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(OperationalError, operational_error_handler)
    app.add_exception_handler(Exception, generic_exception_handler)
