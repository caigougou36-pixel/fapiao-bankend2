"""duplicate.py 单测：精确查重（跨主体）/ 疑似查重（跨主体三要素）/ 黑名单查重。
FOUNDATION §五：同一发票号在任意主体下只允许一次 → 精确/疑似查重均不按 entity_id 过滤。"""
import pytest
from datetime import date, datetime, timezone
from decimal import Decimal
from app.models.ticket import Ticket
from app.models.duplicate_blacklist import DuplicateBlacklist
from app.services.duplicate import find_exact_duplicate, find_fuzzy_duplicates, find_blacklist_match


async def _mk(db, **kw):
    defaults = dict(user_id="u1", entity_id="e1", amount=Decimal("10.00"),
                    invoice_number="INV1", expense_date=datetime(2026, 1, 1), category="transport")
    defaults.update(kw)
    t = Ticket(**defaults)
    db.add(t)
    await db.commit()
    return t


# === 精确查重（跨主体）===
async def test_exact_duplicate_hit(db):
    await _mk(db, invoice_number="DUP")
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP")  # 不传 entity_id（跨主体）
    assert len(rows) == 1


async def test_exact_duplicate_cross_entity(db):
    """跨主体：同 invoice_number 在不同 entity 下仍应命中（FOUNDATION §五核心规则）。"""
    await _mk(db, entity_id="e1", invoice_number="DUP")
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP")
    assert len(rows) == 1  # 即使查询方属于别的主体，跨主体查询也命中


async def test_exact_duplicate_exclude_self(db):
    t = await _mk(db, invoice_number="DUP")
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP", exclude_id=t.id)
    assert rows == []


async def test_exact_duplicate_deleted_excluded(db):
    t = await _mk(db, invoice_number="DUP")
    t.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP")
    assert rows == []


# === 疑似查重（跨主体，金额+日期+消费类型三要素）===
async def test_fuzzy_duplicate_hit(db):
    await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"), date(2026, 1, 1), "transport")
    assert len(rows) == 1


async def test_fuzzy_duplicate_category_mismatch(db):
    """消费类型不同 → 不命中（三要素之一不满足）。"""
    await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"), date(2026, 1, 1), "hotel")
    assert rows == []


async def test_fuzzy_duplicate_datetime_input(db):
    """传入 datetime 也能正确按日匹配（内部归一成 date，修 isoformat 带 T 的 bug）。"""
    await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1, 14, 30), category="dining")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"),
                                       datetime(2026, 1, 1, 9, 0), "dining")
    assert len(rows) == 1  # 同日不同时刻仍命中


async def test_fuzzy_duplicate_exclude_self(db):
    """exclude_id 排除自身（编辑票据时查重用）。"""
    t = await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"),
                                       date(2026, 1, 1), "transport", exclude_id=t.id)
    assert rows == []


async def test_fuzzy_duplicate_deleted_excluded(db):
    """已软删的票据不参与疑似查重。"""
    t = await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    t.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"), date(2026, 1, 1), "transport")
    assert rows == []


# === 黑名单查重 ===
async def test_blacklist_not_expired(db):
    db.add(DuplicateBlacklist(user_id="u1", invoice_number="BL1", expires_at=datetime(2099, 1, 1)))
    await db.commit()
    rows = await find_blacklist_match(db, DuplicateBlacklist, "u1", "BL1")
    assert len(rows) == 1


async def test_blacklist_null_expires_never_expires(db):
    db.add(DuplicateBlacklist(user_id="u1", invoice_number="BL2", expires_at=None))
    await db.commit()
    rows = await find_blacklist_match(db, DuplicateBlacklist, "u1", "BL2")
    assert len(rows) == 1  # NULL 视为永不过期
