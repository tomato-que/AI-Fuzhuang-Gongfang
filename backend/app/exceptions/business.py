"""
自定义异常类。

所有业务异常继承 BusinessException。
"""

from typing import Optional


class BusinessException(Exception):
    """业务异常基类"""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        request_id: Optional[str] = None
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.request_id = request_id
        super().__init__(message)


# 认证相关异常
class AuthenticationError(BusinessException):
    """认证失败"""
    def __init__(self, message: str = "认证失败，请重新登录"):
        super().__init__("AUTHENTICATION_ERROR", message, 401)


class PermissionDeniedError(BusinessException):
    """权限不足"""
    def __init__(self, message: str = "权限不足"):
        super().__init__("PERMISSION_DENIED", message, 403)


# 文件相关异常
class FileTooLargeError(BusinessException):
    """文件过大"""
    def __init__(self, max_size_mb: int):
        super().__init__(
            "FILE_TOO_LARGE",
            f"文件超过 {max_size_mb}MB，请压缩后重新上传",
            400
        )


class UnsupportedFileTypeError(BusinessException):
    """不支持的文件类型"""
    def __init__(self, file_type: str):
        super().__init__(
            "UNSUPPORTED_FILE_TYPE",
            f"不支持的文件类型：{file_type}",
            400
        )


class FileCorruptedError(BusinessException):
    """文件损坏"""
    def __init__(self):
        super().__init__(
            "FILE_CORRUPTED",
            "文件损坏或格式不正确，请重新上传",
            400
        )


# 资源相关异常
class ResourceNotFoundError(BusinessException):
    """资源不存在"""
    def __init__(self, resource_type: str, resource_id: str):
        super().__init__(
            "RESOURCE_NOT_FOUND",
            f"{resource_type} {resource_id} 不存在",
            404
        )


class ResourceAccessDeniedError(BusinessException):
    """无权访问资源"""
    def __init__(self, resource_type: str):
        super().__init__(
            "RESOURCE_ACCESS_DENIED",
            f"无权访问该{resource_type}",
            403
        )


# 任务相关异常
class TaskAlreadyExistsError(BusinessException):
    """任务已存在（幂等性）"""
    def __init__(self, task_id: str):
        super().__init__(
            "TASK_ALREADY_EXISTS",
            f"任务已存在：{task_id}",
            409
        )


class InvalidTaskStateError(BusinessException):
    """任务状态不允许该操作"""
    def __init__(self, current_state: str, operation: str):
        super().__init__(
            "INVALID_TASK_STATE",
            f"任务状态 {current_state} 不允许 {operation} 操作",
            400
        )


class TaskRetryLimitExceededError(BusinessException):
    """任务重试次数超限"""
    def __init__(self):
        super().__init__(
            "TASK_RETRY_LIMIT_EXCEEDED",
            "任务重试次数已达上限",
            400
        )


# 输入校验异常
class InvalidInputError(BusinessException):
    """输入参数无效"""
    def __init__(self, field: str, reason: str):
        super().__init__(
            "INVALID_INPUT",
            f"参数 {field} 无效：{reason}",
            400
        )


class ContentViolationError(BusinessException):
    """内容违规"""
    def __init__(self, reason: str):
        super().__init__(
            "CONTENT_VIOLATION",
            f"内容违规：{reason}",
            400
        )


# 系统相关异常
class ServiceUnavailableError(BusinessException):
    """服务不可用"""
    def __init__(self, service_name: str):
        super().__init__(
            "SERVICE_UNAVAILABLE",
            f"{service_name} 服务暂时不可用，请稍后重试",
            503
        )


class RateLimitExceededError(BusinessException):
    """请求频率超限"""
    def __init__(self):
        super().__init__(
            "RATE_LIMIT_EXCEEDED",
            "请求过于频繁，请稍后再试",
            429
        )
