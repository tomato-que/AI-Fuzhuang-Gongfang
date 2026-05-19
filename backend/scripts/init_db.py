"""
数据库初始化脚本。
- 创建所有表
- 创建默认 admin 用户
- 初始化 provider_configs 记录

用法：
  cd backend
  set PYTHONPATH=.
  python scripts/init_db.py
"""

import sys
import os

# 确保 backend 目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.models.user import User
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask
from app.models.provider_config import ProviderConfig
from app.api.auth import hash_password
from app.core.config import settings


def init_db():
    print("=" * 50)
    print("正在创建数据库表...")
    Base.metadata.create_all(bind=engine)
    print("数据库表创建完成。")

    db = SessionLocal()
    try:
        # 创建默认 admin 用户
        admin = db.query(User).filter(
            User.username == settings.DEFAULT_ADMIN_USERNAME
        ).first()
        if admin is None:
            admin = User(
                username=settings.DEFAULT_ADMIN_USERNAME,
                hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
                role="admin",
            )
            db.add(admin)
            db.flush()
            print(f"默认管理员已创建：{settings.DEFAULT_ADMIN_USERNAME}")
            print(f"  默认密码：{settings.DEFAULT_ADMIN_PASSWORD}")
            print(f"  请登录后立即修改密码！")
        else:
            print(f"管理员用户已存在：{admin.username}")

        # 初始化 provider_configs
        default_providers = [
            {
                "provider": "mock",
                "display_name": "Mock Provider（测试用）",
                "is_enabled": True,
                "default_model_name": "mock-v1",
                "commercial_use_checked": True,
                "license_note": "内部测试，无商用限制",
            },
            {
                "provider": "comfyui",
                "display_name": "ComfyUI",
                "is_enabled": True,
                "default_model_name": "comfyui-local",
                "base_url": settings.COMFYUI_BASE_URL,
                "commercial_use_checked": False,
                "license_note": "需确认所有节点和模型的商业授权",
            },
            {
                "provider": "openai_image",
                "display_name": "OpenAI 图像 API（预留）",
                "is_enabled": False,
                "default_model_name": settings.OPENAI_IMAGE_MODEL or "gpt-image-1",
                "commercial_use_checked": False,
                "license_note": "接入前需确认商用授权",
            },
            {
                "provider": "gemini_image",
                "display_name": "Gemini 图像（预留）",
                "is_enabled": False,
                "default_model_name": settings.GEMINI_IMAGE_MODEL or "",
                "commercial_use_checked": False,
                "license_note": "接入前需确认商用授权",
            },
            {
                "provider": "jimeng",
                "display_name": "即梦（预留）",
                "is_enabled": False,
                "default_model_name": settings.JIMENG_IMAGE_MODEL or "",
                "commercial_use_checked": False,
                "license_note": "接入前需确认 API 官方性和商用授权",
            },
            {
                "provider": "kling",
                "display_name": "Kling（预留）",
                "is_enabled": False,
                "default_model_name": settings.KLING_IMAGE_MODEL or "",
                "commercial_use_checked": False,
                "license_note": "接入前需确认 API 官方性和商用授权",
            },
        ]

        for p in default_providers:
            existing = db.query(ProviderConfig).filter(
                ProviderConfig.provider == p["provider"]
            ).first()
            if existing is None:
                db.add(ProviderConfig(**p))
                print(f"Provider 已注册：{p['provider']} -> {p['display_name']}")
            else:
                print(f"Provider 已存在：{p['provider']}")

        db.commit()
        print("数据库初始化完成。")
        print("=" * 50)

    except Exception as e:
        db.rollback()
        print(f"初始化失败：{e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
