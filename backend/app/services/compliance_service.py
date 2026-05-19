"""
合规检查服务。

检查用户输入是否包含违规内容：
- 名人、明星、网红
- 品牌仿冒
- 奢侈品牌
- 影视动漫 IP
- 敏感词
"""

import re
from typing import Tuple, Optional


# 敏感词列表（示例，实际应从配置文件或数据库加载）
CELEBRITY_KEYWORDS = [
    "周杰伦", "jay chou", "taylor swift", "泰勒",
    "成龙", "jackie chan", "范冰冰", "angelababy",
    "鹿晗", "吴亦凡", "蔡徐坤", "肖战", "王一博",
    "celebrity", "famous person", "star", "idol"
]

BRAND_KEYWORDS = [
    "louis vuitton", "lv", "gucci", "prada", "chanel",
    "hermes", "爱马仕", "香奈儿", "古驰", "普拉达",
    "nike", "adidas", "supreme", "off-white",
    "balenciaga", "巴黎世家", "耐克", "阿迪达斯"
]

IP_KEYWORDS = [
    "marvel", "漫威", "dc", "蝙蝠侠", "batman",
    "superman", "超人", "spider-man", "蜘蛛侠",
    "harry potter", "哈利波特", "pokemon", "宝可梦",
    "disney", "迪士尼", "mickey mouse", "米老鼠"
]

SENSITIVE_KEYWORDS = [
    "nude", "naked", "porn", "sex", "裸体", "色情",
    "violence", "blood", "gore", "暴力", "血腥",
    "drug", "cocaine", "毒品", "海洛因",
    "weapon", "gun", "knife", "武器", "枪", "刀"
]


class ComplianceService:
    """合规检查服务"""

    def __init__(self):
        self.celebrity_keywords = CELEBRITY_KEYWORDS
        self.brand_keywords = BRAND_KEYWORDS
        self.ip_keywords = IP_KEYWORDS
        self.sensitive_keywords = SENSITIVE_KEYWORDS

    def check_text(self, text: str) -> Tuple[bool, Optional[str]]:
        """
        检查文本是否合规。

        Args:
            text: 待检查的文本

        Returns:
            (is_compliant, reason)
            - is_compliant: True 表示合规，False 表示违规
            - reason: 违规原因，合规时为 None
        """
        if not text:
            return True, None

        text_lower = text.lower()

        # 检查名人
        for keyword in self.celebrity_keywords:
            if keyword.lower() in text_lower:
                return False, f"不允许生成名人相关内容：{keyword}"

        # 检查品牌
        for keyword in self.brand_keywords:
            if keyword.lower() in text_lower:
                return False, f"不允许仿冒品牌：{keyword}"

        # 检查 IP
        for keyword in self.ip_keywords:
            if keyword.lower() in text_lower:
                return False, f"不允许使用受版权保护的 IP：{keyword}"

        # 检查敏感词
        for keyword in self.sensitive_keywords:
            if keyword.lower() in text_lower:
                return False, f"内容包含敏感词：{keyword}"

        return True, None

    def check_prompt(self, prompt: str, negative_prompt: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        检查 prompt 是否合规。

        Args:
            prompt: 正面 prompt
            negative_prompt: 负面 prompt

        Returns:
            (is_compliant, reason)
        """
        # 检查正面 prompt
        is_compliant, reason = self.check_text(prompt)
        if not is_compliant:
            return False, reason

        # 检查负面 prompt
        if negative_prompt:
            is_compliant, reason = self.check_text(negative_prompt)
            if not is_compliant:
                return False, reason

        return True, None

    def check_elements(self, elements: list[str]) -> Tuple[bool, Optional[str]]:
        """
        检查元素列表是否合规。

        Args:
            elements: 元素列表

        Returns:
            (is_compliant, reason)
        """
        if not elements:
            return True, None

        for element in elements:
            is_compliant, reason = self.check_text(element)
            if not is_compliant:
                return False, reason

        return True, None

    def check_length(self, text: str, max_length: int, field_name: str) -> Tuple[bool, Optional[str]]:
        """
        检查文本长度。

        Args:
            text: 待检查的文本
            max_length: 最大长度
            field_name: 字段名称

        Returns:
            (is_valid, reason)
        """
        if not text:
            return True, None

        if len(text) > max_length:
            return False, f"{field_name} 超过最大长度 {max_length} 字符"

        return True, None


# 全局单例
compliance_service = ComplianceService()
