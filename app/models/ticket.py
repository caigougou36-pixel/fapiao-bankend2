"""
票据表（预留结构，不实现业务逻辑）。
字段对齐 iOS SwiftData Ticket 模型。

阶段 0a：继承 SoftDeleteModel（deleted_at 墓碑，sync 用）；
status 改字符串存储（对齐 iOS rawValue）；新增 images 字段（image_paths 保留为 legacy）。
（ReimbursementEntity / Trip / DuplicateBlacklist 已拆到各自模块，向后兼容经 __init__ 保留。）
"""
from datetime import datetime
from decimal import Decimal
from sqlalchemy import String, Integer, Numeric, DateTime, Text, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import SoftDeleteModel


class Ticket(SoftDeleteModel):
    """票据表（预留）"""
    __tablename__ = "tickets"
    __table_args__ = (
        Index("idx_tickets_expense_date", "expense_date"),
        Index("idx_tickets_status", "status"),
        Index("idx_tickets_created_at", "created_at"),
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
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unreimbursed",
        comment="状态：unreimbursed/exported/reimbursed/voided/pendingReceipt/pendingConfirm/noReceipt",
    )
    image_paths: Mapped[str | None] = mapped_column(Text, nullable=True, comment="图片路径（JSON数组，legacy 字段）")
    images: Mapped[list | None] = mapped_column(JSON, nullable=True, comment="图片对象数组（ReceiptImage JSON）")
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    source_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="来源记录ID（补票关联）")
    is_anomalous: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="异常标记：0正常 1异常")
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="状态变更时间")
    exported_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="导出时间")
    invoice_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="开票链接（扫码开票）")
