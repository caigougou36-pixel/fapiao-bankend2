"""报销主体表（预留结构，不实现业务逻辑）。字段对齐 iOS SwiftData ReimbursementEntity。"""
from sqlalchemy import String, Integer
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import SoftDeleteModel


class ReimbursementEntity(SoftDeleteModel):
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

    # 开票信息（Phase 6 扫码开票，v2 拆分 7 字段，全 nullable）
    invoice_title: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="开票名称")
    tax_id: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="统一社会信用代码/税号")
    register_address: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="注册地址")
    register_phone: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="注册电话")
    bank_name: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="开户银行")
    bank_account_number: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="银行账号")
    invoice_email: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="接收发票邮箱")
