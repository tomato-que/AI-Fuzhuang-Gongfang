"""
全局配置读取。

所有配置从 .env 文件读取，不硬编码任何敏感值。
配置项分为：
  - 数据库
  - Redis
  - MinIO
  - Provider
  - 输出尺寸
  - 输出格式
  - 系统限制
  - JWT
  - 默认管理员
"""

import os
import re
from dotenv import load_dotenv, find_dotenv

# 自动从当前目录向上查找 .env 文件
load_dotenv(find_dotenv())


def _int(key: str, default: int) -> int:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _float(key: str, default: float) -> float:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return float(val)
    except ValueError:
        return default


def _bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("true", "1", "yes")


def _str(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def _resolve_db_url() -> str:
    """
    解析数据库连接地址。
    如果设置了 DB_HOST 环境变量，用它替换 URL 中的主机名。
    这用于解决 Docker Desktop WSL2 环境下 localhost 无法连接的问题。
    """
    url = _str(
        "DATABASE_URL",
        "postgresql://menswear:menswear_pass@localhost:5432/menswear_ai",
    )
    db_host = os.getenv("DB_HOST")
    if db_host:
        # 替换 URL 中的主机名（@ 和 : 之间）
        url = re.sub(r"@[^:]+:", f"@{db_host}:", url)
    return url


class Settings:
    # --- 应用信息 ---
    APP_NAME: str = "menswear-ai-studio"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = _bool("DEBUG", False)

    # --- 数据库 ---
    # 注意：Docker Desktop WSL2 环境下，可能需要 DB_HOST 来指定 WSL2 IP
    DATABASE_URL: str = _resolve_db_url()

    # --- Redis ---
    REDIS_URL: str = _str("REDIS_URL", "redis://localhost:6379/0")

    # --- MinIO ---
    MINIO_ENDPOINT: str = _str("MINIO_ENDPOINT", "http://localhost:9000")
    MINIO_ACCESS_KEY: str = _str("MINIO_ACCESS_KEY", "menswear_minio")
    MINIO_SECRET_KEY: str = _str("MINIO_SECRET_KEY", "menswear_minio_pass")
    MINIO_RAW_BUCKET: str = _str("MINIO_RAW_BUCKET", "raw-images")
    MINIO_PROCESSED_BUCKET: str = _str("MINIO_PROCESSED_BUCKET", "processed-images")
    MINIO_GENERATED_BUCKET: str = _str("MINIO_GENERATED_BUCKET", "generated-images")
    MINIO_EXPORT_BUCKET: str = _str("MINIO_EXPORT_BUCKET", "exports")
    MINIO_SECURE: bool = _bool("MINIO_SECURE", False)

    # --- 默认 AI Provider ---
    DEFAULT_PROVIDER: str = _str("DEFAULT_PROVIDER", "mock")
    DEFAULT_RESTYLE_PROVIDER: str = _str("DEFAULT_RESTYLE_PROVIDER", "mock")
    DEFAULT_VIDEO_PROVIDER: str = _str("DEFAULT_VIDEO_PROVIDER", "mock")

    # --- ComfyUI ---
    COMFYUI_BASE_URL: str = _str("COMFYUI_BASE_URL", "http://127.0.0.1:8188")

    # --- 第三方 Provider Key（只有 Key，没有写死其他配置） ---
    OPENAI_API_KEY: str = _str("OPENAI_API_KEY", "")
    OPENAI_IMAGE_MODEL: str = _str("OPENAI_IMAGE_MODEL", "gpt-image-1")
    OPENAI_IMAGE_BASE_URL: str = _str("OPENAI_IMAGE_BASE_URL", "")

    GEMINI_API_KEY: str = _str("GEMINI_API_KEY", "")
    GEMINI_IMAGE_MODEL: str = _str("GEMINI_IMAGE_MODEL", "")
    GEMINI_IMAGE_BASE_URL: str = _str("GEMINI_IMAGE_BASE_URL", "")

    JIMENG_API_KEY: str = _str("JIMENG_API_KEY", "")
    JIMENG_IMAGE_MODEL: str = _str("JIMENG_IMAGE_MODEL", "")
    JIMENG_IMAGE_BASE_URL: str = _str("JIMENG_IMAGE_BASE_URL", "")
    JIMENG_VIDEO_MODEL: str = _str("JIMENG_VIDEO_MODEL", "")
    JIMENG_VIDEO_BASE_URL: str = _str("JIMENG_VIDEO_BASE_URL", "")

    KLING_API_KEY: str = _str("KLING_API_KEY", "")
    KLING_IMAGE_MODEL: str = _str("KLING_IMAGE_MODEL", "")
    KLING_IMAGE_BASE_URL: str = _str("KLING_IMAGE_BASE_URL", "")
    KLING_VIDEO_MODEL: str = _str("KLING_VIDEO_MODEL", "")
    KLING_VIDEO_BASE_URL: str = _str("KLING_VIDEO_BASE_URL", "")

    STABILITY_API_KEY: str = _str("STABILITY_API_KEY", "")
    STABILITY_MODEL: str = _str("STABILITY_MODEL", "sd3-large")
    STABILITY_BASE_URL: str = _str("STABILITY_BASE_URL", "https://api.stability.ai")

    REPLICATE_API_TOKEN: str = _str("REPLICATE_API_TOKEN", "")
    REPLICATE_MODEL: str = _str("REPLICATE_MODEL", "black-forest-labs/flux-1.1-pro")
    REPLICATE_VIDEO_MODEL: str = _str("REPLICATE_VIDEO_MODEL", "stability-ai/stable-video-diffusion")
    REPLICATE_BASE_URL: str = _str("REPLICATE_BASE_URL", "https://api.replicate.com")

    # --- 输出尺寸 ---
    DEFAULT_WIDTH: int = _int("DEFAULT_WIDTH", 1200)
    DEFAULT_HEIGHT: int = _int("DEFAULT_HEIGHT", 1600)
    MIN_OUTPUT_WIDTH: int = _int("MIN_OUTPUT_WIDTH", 512)
    MIN_OUTPUT_HEIGHT: int = _int("MIN_OUTPUT_HEIGHT", 512)
    MAX_OUTPUT_WIDTH: int = _int("MAX_OUTPUT_WIDTH", 2048)
    MAX_OUTPUT_HEIGHT: int = _int("MAX_OUTPUT_HEIGHT", 3072)

    # --- 输出格式 ---
    DEFAULT_OUTPUT_FORMAT: str = _str("DEFAULT_OUTPUT_FORMAT", "jpg")
    DEFAULT_JPEG_QUALITY: int = _int("DEFAULT_JPEG_QUALITY", 92)
    DEFAULT_WEBP_QUALITY: int = _int("DEFAULT_WEBP_QUALITY", 92)
    PNG_COMPRESSION_LEVEL: int = _int("PNG_COMPRESSION_LEVEL", 6)
    ALLOW_TRANSPARENT_OUTPUT: bool = _bool("ALLOW_TRANSPARENT_OUTPUT", False)
    DEFAULT_BACKGROUND_COLOR: str = _str("DEFAULT_BACKGROUND_COLOR", "white")

    # --- 缩放模式 ---
    DEFAULT_RESIZE_MODE: str = _str("DEFAULT_RESIZE_MODE", "contain")
    ALLOW_RESIZE_MODES: str = _str("ALLOW_RESIZE_MODES", "contain,crop")

    # --- 系统限制 ---
    MAX_RETRIES: int = _int("MAX_RETRIES", 2)
    MAX_UPLOAD_SIZE_MB: int = _int("MAX_UPLOAD_SIZE_MB", 20)
    MAX_INPUT_LONG_SIDE: int = _int("MAX_INPUT_LONG_SIDE", 2048)
    MAX_INPUT_TOTAL_PIXELS: int = _int("MAX_INPUT_TOTAL_PIXELS", 16777216)  # 4096*4096
    MAX_BATCH_ITEMS: int = _int("MAX_BATCH_ITEMS", 50)
    MAX_CONCURRENT_TASKS: int = _int("MAX_CONCURRENT_TASKS", 10)
    TASK_TIMEOUT_SECONDS: int = _int("TASK_TIMEOUT_SECONDS", 600)

    # --- JWT ---
    JWT_SECRET_KEY: str = _str("JWT_SECRET_KEY", "please_change_this_secret")
    JWT_ALGORITHM: str = _str("JWT_ALGORITHM", "HS256")
    JWT_EXPIRE_MINUTES: int = _int("JWT_EXPIRE_MINUTES", 1440)

    # --- 默认管理员 ---
    DEFAULT_ADMIN_USERNAME: str = _str("DEFAULT_ADMIN_USERNAME", "admin")
    DEFAULT_ADMIN_PASSWORD: str = _str("DEFAULT_ADMIN_PASSWORD", "change_me_please")


# 全局单例
settings = Settings()
