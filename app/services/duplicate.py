"""查重基础查询工具。

FOUNDATION §五 查重规则（核心契约）：
- 精确查重：**跨报销主体**，同发票号 → 直接拦截
- 疑似查重：**跨主体**，金额 + 开票日期 + 消费类型 三要素（不含发票号）
- 黑名单：发票号在有效期内（expires_at NULL 视为永不过期）

调用方（阶段 1 ticket service）传入 model 类，避免本模块 import model 造成循环依赖。
"""
from sqlalchemy import Select, func
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from datetime import date, datetime, timezone


async def find_exact_duplicate(db: AsyncSession, Ticket_cls, user_id: str,
                               invoice_number: str, exclude_id: str | None = None) -> list:
    """精确查重（**跨报销主体**）：同用户 + 同发票号 + 未删除。

    FOUNDATION §五：同一发票号在任意主体下只允许一次 → **不按 entity_id 过滤**。
    """
    stmt = Select(Ticket_cls).where(
        Ticket_cls.user_id == user_id,
        Ticket_cls.invoice_number == invoice_number,
        Ticket_cls.deleted_at.is_(None),
    )
    if exclude_id:
        stmt = stmt.where(Ticket_cls.id != exclude_id)
    return list((await db.execute(stmt)).scalars().all())


async def find_fuzzy_duplicates(db: AsyncSession, Ticket_cls, user_id: str,
                                amount: Decimal, expense_date, category: str,
                                exclude_id: str | None = None) -> list:
    """疑似查重（**跨主体**）：同用户 + 同金额 + 同日期 + 同消费类型 + 未删除。

    FOUNDATION §五：金额 + 开票日期 + 消费类型三要素（不含发票号、跨主体）。
    expense_date 若传 datetime 先归一成 date，再 isoformat 与 func.date() 比较
    （修 `2026-01-01T00:00:00` vs SQL `DATE()`=`2026-01-01` 不匹配的 bug）。
    """
    if isinstance(expense_date, datetime):
        expense_date = expense_date.date()
    stmt = Select(Ticket_cls).where(
        Ticket_cls.user_id == user_id,
        Ticket_cls.amount == amount,
        func.date(Ticket_cls.expense_date) == expense_date.isoformat(),
        Ticket_cls.category == category,
        Ticket_cls.deleted_at.is_(None),
    )
    if exclude_id:
        stmt = stmt.where(Ticket_cls.id != exclude_id)
    return list((await db.execute(stmt)).scalars().all())


async def find_blacklist_match(db: AsyncSession, Blacklist_cls,
                               user_id: str, invoice_number: str) -> list:
    """黑名单查重：发票号在有效期内（expires_at NULL 视为永不过期）。

    注：now 用 UTC aware；MySQL 生产正确。SQLite 单测里 expires_at 若为 naive，
    SQLAlchemy 按字符串比较仍可正确判定有效期（2099 > 2026），不致误判。
    """
    now = datetime.now(timezone.utc)
    stmt = Select(Blacklist_cls).where(
        Blacklist_cls.user_id == user_id,
        Blacklist_cls.invoice_number == invoice_number,
        Blacklist_cls.deleted_at.is_(None),
        (Blacklist_cls.expires_at > now) | (Blacklist_cls.expires_at.is_(None)),
    )
    return list((await db.execute(stmt)).scalars().all())
