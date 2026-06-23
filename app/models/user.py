"""
用户模型
对应 users 表，存储用户基本信息
支持手机号登录和微信登录
"""
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import UserBaseModel


class User(UserBaseModel):
    """用户表"""
    __tablename__ = "users"
    __table_args__ = (
        Index("idx_status", "status"),
        Index("idx_created_at", "created_at"),
        {"comment": "用户表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    # 手机号（短信登录用；用户名密码注册的用户可为 NULL）
    phone: Mapped[str | None] = mapped_column(
        String(20), unique=True, nullable=True, index=True, comment="手机号"
    )
    # 用户名（用户名密码登录用）
    username: Mapped[str | None] = mapped_column(
        String(50), unique=True, nullable=True, index=True, comment="用户名"
    )
    # 密码哈希（bcrypt）
    password_hash: Mapped[str | None] = mapped_column(
        String(255), nullable=True, default=None, comment="密码哈希"
    )
    # 用户昵称
    nickname: Mapped[str | None] = mapped_column(
        String(50), nullable=True, default=None, comment="昵称"
    )
    # 头像 URL
    avatar: Mapped[str | None] = mapped_column(
        String(500), nullable=True, default=None, comment="头像URL"
    )
    # 微信 OpenID（微信登录用）
    wechat_openid: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True, default=None, comment="微信OpenID"
    )
    # 微信 UnionID（多应用联合用）
    wechat_unionid: Mapped[str | None] = mapped_column(
        String(100), nullable=True, default=None, comment="微信UnionID"
    )
    # 账号状态：1 正常，2 禁用
    status: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, comment="状态：1正常 2禁用"
    )
    # 最后登录时间
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, default=None, comment="最后登录时间"
    )
    # 最后登录 IP
    last_login_ip: Mapped[str | None] = mapped_column(
        String(50), nullable=True, default=None, comment="最后登录IP"
    )
