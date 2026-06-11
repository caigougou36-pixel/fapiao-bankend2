"""
票据相关模型（预留结构，不实现业务逻辑）
包含：票据表、报销主体表、出差行程表、查重黑名单表
字段与 iOS 客户端 SwiftData 模型对齐
"""
from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Integer, Numeric, DateTime, Text, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import BaseModel


class Ticket(BaseModel):
    """票据表（预留）"""
    __tablename__ = "tickets"
    __table_args__ = (
        Index("idx_expense_date", "expense_date"),
        Index("idx_status", "status"),
        Index("idx_created_at", "created_at"),
        {"comment": "票据表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="报销主体ID")
    trip_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="出差行程ID")
    invoice_number: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True, comment="发票号码")
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0, comment="金额")
    original_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True, comment="原始金额")
    expense_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="消费日期")
    merchant_name: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="商户名称")
    category: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="消费类别")
    status: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
        comment="状态：0未报销 1已导出 2已报销 3已作废 4待补票 5待确认 6无票",
    )
    image_paths: Mapped[str | None] = mapped_column(Text, nullable=True, comment="图片路径（JSON数组）")
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    source_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="来源记录ID（补票关联）")
    is_anomalous: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="异常标记：0正常 1异常")
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="状态变更时间")
    exported_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="导出时间")


class ReimbursementEntity(BaseModel):
    """报销主体表（预留）"""
    __tablename__ = "reimbursement_entities"
    __table_args__ = (
        {"comment": "报销主体表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="主体名称")
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="主体类型")
    theme_color: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="主题色")
    is_default: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="是否默认：0否 1是")


class Trip(BaseModel):
    """出差行程表（预留）"""
    __tablename__ = "trips"
    __table_args__ = (
        {"comment": "出差行程表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="报销主体ID")
    title: Mapped[str] = mapped_column(String(200), nullable=False, comment="行程标题")
    destination: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="目的地")
    start_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="开始日期")
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="结束日期")
    company: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="出差公司")
    has_budget: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="是否有预算：0否 1是")
    budget_items: Mapped[str | None] = mapped_column(Text, nullable=True, comment="预算明细（JSON）")
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    calendar_event_id: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="日历事件ID")
    reminder_id: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="提醒ID")


class DuplicateBlacklist(BaseModel):
    """查重黑名单表（预留）"""
    __tablename__ = "duplicate_blacklist"
    __table_args__ = (
        {"comment": "查重黑名单表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    invoice_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True, comment="发票号码")
    source_ticket_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="来源票据ID")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="过期时间（默认1年）")
