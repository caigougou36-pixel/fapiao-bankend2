"""
认证相关数据校验模型
登录、注册、令牌刷新等接口的入参校验
"""
from pydantic import BaseModel, Field
from pydantic.alias_generators import to_camel


class SMSCodeRequest(BaseModel):
    """发送短信验证码请求"""
    phone: str = Field(
        ...,
        pattern=r"^1[3-9]\d{9}$",
        description="手机号",
        examples=["13800138000"],
    )


class SMSLoginRequest(BaseModel):
    """短信验证码登录请求"""
    phone: str = Field(
        ...,
        pattern=r"^1[3-9]\d{9}$",
        description="手机号",
        examples=["13800138000"],
    )
    code: str = Field(
        ...,
        min_length=4,
        max_length=6,
        description="短信验证码",
        examples=["123456"],
    )


class WechatLoginRequest(BaseModel):
    """微信登录请求"""
    code: str = Field(..., description="微信授权 code")
    user_info: dict | None = Field(default=None, description="微信用户信息（可选）")


class TokenRefreshRequest(BaseModel):
    """刷新令牌请求"""
    refresh_token: str = Field(..., description="刷新令牌")


class PasswordRegisterRequest(BaseModel):
    """用户名密码注册请求"""
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_]+$",
        description="用户名（3-50 位字母数字下划线）",
        examples=["alice"],
    )
    password: str = Field(
        ...,
        min_length=6,
        max_length=64,
        description="密码（6-64 位）",
        examples=["abc123"],
    )


class PasswordLoginRequest(BaseModel):
    """用户名密码登录请求"""
    username: str = Field(..., description="用户名", examples=["alice"])
    password: str = Field(..., description="密码", examples=["abc123"])


class LoginResponseData(BaseModel):
    """登录响应数据"""
    user_id: str = Field(..., description="用户ID")
    phone: str = Field(..., description="手机号")
    nickname: str | None = Field(default=None, description="昵称")
    avatar: str | None = Field(default=None, description="头像URL")
    access_token: str = Field(..., description="访问令牌")
    refresh_token: str = Field(..., description="刷新令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    expires_in: int = Field(..., description="访问令牌过期时间（秒）")
    refresh_expires_in: int = Field(..., description="刷新令牌过期时间（秒）")


# ===== iOS 对接契约（驼峰，对齐 iOS TokenResponse / UserInfo）=====
class UserInfo(BaseModel):
    """用户信息。/me 直接返回此结构；/login /register /refresh 嵌套在 TokenData.user。"""
    id: str
    username: str | None = None
    nickname: str | None = None
    avatar: str | None = None
    phone: str | None = None


class TokenData(BaseModel):
    """登录/注册/刷新返回的 token 数据（驼峰 alias 对齐 iOS TokenResponse）。"""
    model_config = {"alias_generator": to_camel, "populate_by_name": True}
    access_token: str
    refresh_token: str
    expires_in: int
    user: UserInfo
