"""
ORM 模型，每个文件对应一张表。
导入所有模型，方便 create_all 和 alembic 自动发现。
"""

from app.models.user import User
from app.models.batch import GenerationBatch
from app.models.task import GenerationTask
from app.models.provider_config import ProviderConfig
from app.models.asset import Asset
from app.models.restyle import RestyleJob, RestyleResult
from app.models.model_video import ModelVideoJob, ModelVideoResult
