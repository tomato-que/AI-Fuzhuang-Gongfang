"""
统一任务状态枚举。

所有 AI 图像和视频任务使用统一状态：
- queued: 已创建，等待执行
- processing: 正在执行
- succeeded: 成功完成
- failed: 执行失败
- cancelled: 用户或管理员取消
- rejected: 因输入违规或不符合要求被拒绝
"""

from enum import Enum


class TaskStatus(str, Enum):
    """任务状态枚举"""
    QUEUED = "queued"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class ReviewStatus(str, Enum):
    """审核状态枚举"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_RETRY = "needs_retry"
    NEEDS_MANUAL_EDIT = "needs_manual_edit"


class BatchStatus(str, Enum):
    """批次状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    PARTIAL_FAILED = "partial_failed"
    FAILED = "failed"
    CANCELLED = "cancelled"


def is_terminal_status(status: str) -> bool:
    """判断是否为终态（不会再变化的状态）"""
    return status in (
        TaskStatus.SUCCEEDED,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
        TaskStatus.REJECTED
    )


def can_retry(status: str) -> bool:
    """判断任务是否可以重试"""
    return status == TaskStatus.FAILED


def can_cancel(status: str) -> bool:
    """判断任务是否可以取消"""
    return status in (TaskStatus.QUEUED, TaskStatus.PROCESSING)
