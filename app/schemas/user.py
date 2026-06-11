"""
用户相关数据校验模型
"""
from pydantic import BaseModel, Field
from datetime import datetime


class UserInfoResponse(BaseModel):
    """用户信息响应"""
    user_id: str = Field(..., description="用户ID")
    phone: str = Field(..., description="手机号")
    nickname: str | None = Field(default=None, description="昵称")
    avatar: str | None = Field(default=None, description="头像URL")
    status: int = Field(default=1, description="状态：1正常 2禁用")
    created_at: datetime | None = Field(default=None, description="注册时间")

    class Config:
        from_attributes = True


class UserUpdateRequest(BaseModel):
    """用户信息更新请求"""
    nickname: str | None = Field(default=None, max_length=50, description="昵称")
    avatar: str | None = Field(default=None, max_length=500, description="头像URL")
