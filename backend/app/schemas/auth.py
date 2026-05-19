"""
认证相关 Pydantic 模型。
"""

from pydantic import BaseModel, field_validator
import re


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    password: str
    nickname: str = ""

    @field_validator("username")
    @classmethod
    def validate_username(cls, v):
        v = v.strip()
        if len(v) < 3 or len(v) > 30:
            raise ValueError("用户名长度需在 3-30 个字符之间")
        if not re.match(r'^[a-zA-Z0-9_一-鿿]+$', v):
            raise ValueError("用户名只能包含字母、数字、下划线或中文")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 6 or len(v) > 50:
            raise ValueError("密码长度需在 6-50 个字符之间")
        return v


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str
    nickname: str = ""


class UserResponse(BaseModel):
    username: str
    role: str
    is_active: bool
    nickname: str = ""
