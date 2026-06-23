"""查重黑名单表（预留结构，不实现业务逻辑）。字段对齐 iOS SwiftData DuplicateBlacklist。"""
from datetime import datetime
from sqlalchemy import String, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import SoftDeleteModel


class DuplicateBlacklist(SoftDeleteModel):
    """查重黑名单表（预留）"""
    __tablename__ = "duplicate_blacklist"
    __table_args__ = (
        {"comment": "查重黑名单表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="报销主体ID")
    invoice_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True, comment="发票号码")
    source_ticket_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="来源票据ID")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="过期时间（默认1年）")
