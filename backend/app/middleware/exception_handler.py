"""
全局异常处理中间件。

捕获所有异常并转换为统一的响应格式。
"""

import uuid
import traceback
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.exceptions.business import BusinessException
from app.common.response import error_response


async def business_exception_handler(request: Request, exc: BusinessException):
    """处理业务异常"""
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            code=exc.code,
            message=exc.message,
            request_id=exc.request_id or str(uuid.uuid4())
        )
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """处理 HTTP 异常"""
    # 将 HTTPException 转换为统一格式
    code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        422: "UNPROCESSABLE_ENTITY",
        429: "TOO_MANY_REQUESTS",
        500: "INTERNAL_SERVER_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
    }

    code = code_map.get(exc.status_code, "HTTP_ERROR")
    message = str(exc.detail) if exc.detail else "请求失败"

    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(
            code=code,
            message=message,
            request_id=str(uuid.uuid4())
        )
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """处理参数校验异常"""
    errors = exc.errors()
    if errors:
        first_error = errors[0]
        field = ".".join(str(loc) for loc in first_error["loc"])
        message = f"参数 {field} 校验失败：{first_error['msg']}"
    else:
        message = "参数校验失败"

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=error_response(
            code="VALIDATION_ERROR",
            message=message,
            request_id=str(uuid.uuid4())
        )
    )


async def general_exception_handler(request: Request, exc: Exception):
    """处理未捕获的异常"""
    # 打印完整堆栈信息用于调试
    print(f"[ERROR] Unhandled exception: {exc}")
    traceback.print_exc()

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response(
            code="INTERNAL_SERVER_ERROR",
            message="服务器内部错误，请稍后重试",
            request_id=str(uuid.uuid4())
        )
    )


def register_exception_handlers(app):
    """注册所有异常处理器"""
    app.add_exception_handler(BusinessException, business_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)
