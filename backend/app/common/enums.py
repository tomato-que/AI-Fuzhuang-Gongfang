"""
统一的枚举类型定义。

包括：
- 任务状态
- 资产类型
- 资产来源
- 改款类型
- 视频类型
等
"""

from enum import Enum


class TaskStatus(str, Enum):
    """任务状态（统一）"""
    QUEUED = "queued"  # 已创建，等待执行
    PROCESSING = "processing"  # 正在执行
    SUCCEEDED = "succeeded"  # 成功完成
    FAILED = "failed"  # 执行失败
    CANCELLED = "cancelled"  # 用户或管理员取消
    REJECTED = "rejected"  # 因输入违规或不符合要求被拒绝


class AssetType(str, Enum):
    """资产类型"""
    RAW_IMAGE = "raw_image"  # 原始上传图片
    GENERATED_IMAGE = "generated_image"  # AI 生成图片
    RESTYLE_IMAGE = "restyle_image"  # 智能改款图片
    VIDEO = "video"  # 视频
    VIDEO_COVER = "video_cover"  # 视频封面
    EXPORT_ZIP = "export_zip"  # 导出压缩包


class AssetSource(str, Enum):
    """资产来源"""
    UPLOAD = "upload"  # 用户上传
    BATCH_GENERATION = "batch_generation"  # 批量生成
    RESTYLE = "restyle"  # 智能改款
    MODEL_VIDEO = "model_video"  # 模特视频
    EXPORT = "export"  # 导出


class RestyleType(str, Enum):
    """改款类型"""
    COLOR = "color"  # 改颜色
    FABRIC = "fabric"  # 改面料
    COLLAR = "collar"  # 改领型
    SLEEVE = "sleeve"  # 改袖型
    FIT = "fit"  # 改版型
    STYLE = "style"  # 改风格
    COLOR_AND_STYLE = "color_and_style"  # 改颜色和风格
    DETAIL = "detail"  # 改细节
    CUSTOM = "custom"  # 自定义


class GarmentCategory(str, Enum):
    """服装类别"""
    JACKET = "jacket"  # 夹克
    COAT = "coat"  # 大衣
    SHIRT = "shirt"  # 衬衫
    T_SHIRT = "t_shirt"  # T恤
    SWEATER = "sweater"  # 毛衣
    PANTS = "pants"  # 裤子
    JEANS = "jeans"  # 牛仔裤
    SHORTS = "shorts"  # 短裤
    SUIT = "suit"  # 西装
    OTHER = "other"  # 其他


class VideoType(str, Enum):
    """视频类型"""
    TRYON_SHOWCASE = "tryon_showcase"  # 试穿展示
    PRODUCT_DISPLAY = "product_display"  # 产品展示
    DETAIL_CLOSEUP = "detail_closeup"  # 细节特写
    ECOMMERCE_SHORT = "ecommerce_short"  # 电商短视频
    CUSTOM = "custom"  # 自定义


class MotionPreset(str, Enum):
    """动作预设"""
    STANDING = "standing"  # 站立
    SLOW_TURN = "slow_turn"  # 慢速转身
    WALKING = "walking"  # 走路
    POSE_CHANGE = "pose_change"  # 换姿势
    DETAIL_ZOOM = "detail_zoom"  # 细节缩放
    CUSTOM = "custom"  # 自定义


class AspectRatio(str, Enum):
    """视频宽高比"""
    RATIO_9_16 = "9:16"  # 竖屏（抖音、快手）
    RATIO_1_1 = "1:1"  # 方形（Instagram）
    RATIO_4_5 = "4:5"  # 竖屏（Instagram）
    RATIO_16_9 = "16:9"  # 横屏（YouTube）
    RATIO_4_3 = "4:3"  # 传统横屏


class UserRole(str, Enum):
    """用户角色"""
    USER = "user"  # 普通用户
    OPERATOR = "operator"  # 操作员
    ADMIN = "admin"  # 管理员
