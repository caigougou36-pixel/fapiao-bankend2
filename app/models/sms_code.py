"""
短信验证码模型
短期存储，用于登录校验
"""
from datetime import datetime
from sqlalchemy import String, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import UserBaseModel


class SmsCode(UserBaseModel):
    """短信验证码表"""
    __tablename__ = "sms_codes"
    __table_args__ = (
        {"comment": "短信验证码表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="用户ID（登录后回填）")
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="手机号")
    code: Mapped[str] = mapped_column(String(6), nullable=False, comment="验证码")
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, comment="过期时间")
    used: Mapped[bool] = mapped_column(Boolean, default=False, comment="是否已使用")
