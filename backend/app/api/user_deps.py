"""
用户端 API 依赖函数。

提供用户认证、权限校验、数据所有权校验等功能。
"""

from typing import Optional
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask
from app.schemas.response import ErrorCode


def get_current_end_user(current_user: User = Depends(get_current_user)) -> User:
    """
    获取当前用户端用户。

    用户端接口必须使用此依赖，确保只有普通用户可以访问。
    admin 和 operator 使用管理后台，不应访问用户端。
    """
    # 暂时允许所有角色访问用户端（过渡期）
    # 后续可以限制为只允许 role='user' 的用户
    return current_user


def verify_batch_ownership(
    batch_id: str,
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db)
) -> GenerationBatch:
    """
    校验批次所有权。

    确保当前用户拥有该批次，或者是管理员。
    """
    batch = db.query(GenerationBatch).filter(GenerationBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "success": False,
                "error": {
                    "code": ErrorCode.RESOURCE_NOT_FOUND,
                    "message": "批次不存在"
                }
            }
        )

    # 检查所有权
    if batch.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "success": False,
                "error": {
                    "code": ErrorCode.OWNERSHIP_REQUIRED,
                    "message": "无权访问此批次"
                }
            }
        )

    return batch


def verify_task_ownership(
    task_id: str,
    current_user: User = Depends(get_current_end_user),
    db: Session = Depends(get_db)
) -> GenerationTask:
    """
    校验任务所有权。

    确保当前用户拥有该任务，或者是管理员。
    """
    task = db.query(GenerationTask).filter(GenerationTask.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "success": False,
                "error": {
                    "code": ErrorCode.RESOURCE_NOT_FOUND,
                    "message": "任务不存在"
                }
            }
        )

    # 检查所有权
    if task.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "success": False,
                "error": {
                    "code": ErrorCode.OWNERSHIP_REQUIRED,
                    "message": "无权访问此任务"
                }
            }
        )

    return task


def check_idempotency(
    idempotency_key: str,
    user_id: str,
    db: Session
) -> Optional[GenerationBatch]:
    """
    检查幂等性键是否已存在。

    如果存在，返回已有的批次；否则返回 None。
    """
    if not idempotency_key:
        return None

    existing = db.query(GenerationBatch).filter(
        GenerationBatch.user_id == user_id,
        GenerationBatch.idempotency_key == idempotency_key
    ).first()

    return existing
