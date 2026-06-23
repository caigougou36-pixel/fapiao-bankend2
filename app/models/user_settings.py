"""
用户配置模型
对应 user_settings 表，存储用户个性化配置
采用 key-value 结构，支持灵活扩展
"""
from sqlalchemy import String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import UserBaseModel


class UserSettings(UserBaseModel):
    """用户配置表"""
    __tablename__ = "user_settings"
    __table_args__ = (
        UniqueConstraint("user_id", "setting_key", name="uk_user_setting"),
        {"comment": "用户配置表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    # 关联用户 ID
    user_id: Mapped[str] = mapped_column(
        String(36), nullable=False, index=True, comment="用户ID"
    )
    # 配置键名
    setting_key: Mapped[str] = mapped_column(
        String(100), nullable=False, comment="配置键名"
    )
    # 配置值（JSON 格式存储复杂配置）
    setting_value: Mapped[str | None] = mapped_column(
        Text, nullable=True, default=None, comment="配置值（JSON格式）"
    )
