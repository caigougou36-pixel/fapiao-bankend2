"""出差行程表（预留结构，不实现业务逻辑）。字段对齐 iOS SwiftData Trip。"""
from datetime import datetime
from sqlalchemy import String, Integer, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import SoftDeleteModel


class Trip(SoftDeleteModel):
    """出差行程表（预留）"""
    __tablename__ = "trips"
    __table_args__ = (
        {"comment": "出差行程表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="报销主体ID")
    trip_type: Mapped[str] = mapped_column(String(50), nullable=False, default="business", comment="出差类型")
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
