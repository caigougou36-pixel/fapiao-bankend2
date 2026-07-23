"""ticket 模块测试：查重三级（跨主体）+ 状态机 + 软删黑名单 + link-trip + batch 原子。

注：直接调 service 用 snake_case dict（route 经 schema model_dump(by_alias=False) 自动转 snake）。
"""
import pytest
from datetime import datetime
from decimal import Decimal
from sqlalchemy import select
from app.services import ticket as ts
from app.services import entity as es
from app.models.ticket import Ticket, DuplicateBlacklist
from app.models.trip import Trip


async def _ent(db, user, name="E1"):
    return await es.create_entity(db, user, {"name": name})


async def _mk(db, user, ent_id, **kw):
    defaults = dict(user_id=user, entity_id=ent_id, amount=Decimal("10.00"),
                    expense_date=datetime(2026, 1, 1), category="transport", status="unreimbursed")
    defaults.update(kw)
    t = Ticket(**defaults)
    db.add(t)
    await db.commit()
    return t


# === from_model invoice_url（Task 5）===
async def test_from_model_includes_invoice_url(db, user):
    from app.schemas.ticket import TicketDTO
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), status="pendingReceipt", amount=Decimal("0"),
                  invoice_url="https://fp.example.com/x")
    dto = TicketDTO.from_model(t)
    assert dto.invoice_url == "https://fp.example.com/x"


# === list/detail 路由含 invoice_url（Task 6 四类路径契约）===
async def test_route_list_includes_invoice_url(client, db, user):
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), status="pendingReceipt", amount=Decimal("0"),
                  invoice_url="https://fp.example.com/list")
    r = await client.get("/api/v1/tickets")
    item = next(i for i in r.json()["data"]["items"] if i["id"] == str(t.id))
    assert item["invoiceUrl"] == "https://fp.example.com/list"


async def test_route_detail_includes_invoice_url(client, db, user):
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), status="pendingReceipt", amount=Decimal("0"),
                  invoice_url="https://fp.example.com/detail")
    r = await client.get(f"/api/v1/tickets/{t.id}")
    assert r.json()["data"]["invoiceUrl"] == "https://fp.example.com/detail"


# === 创建 + 查重 ===
async def test_create_ticket(db, user):
    ent = await _ent(db, user)
    t = await ts.create_ticket(db, user, {"entity_id": str(ent.id), "amount": "10.00", "expense_date": datetime(2026, 1, 1)})
    assert t.amount == Decimal("10.00") and t.status == "unreimbursed"


async def test_create_amount_positive(db, user):
    ent = await _ent(db, user)
    with pytest.raises(ValueError):
        await ts.create_ticket(db, user, {"entity_id": str(ent.id), "amount": "0", "expense_date": datetime(2026, 1, 1)})


async def test_create_exact_duplicate_blocked(db, user):
    ent = await _ent(db, user)
    await _mk(db, user, str(ent.id), invoice_number="DUP")
    with pytest.raises(ValueError):
        await ts.create_ticket(db, user, {"entity_id": str(ent.id), "amount": "10.00", "expense_date": datetime(2026, 1, 1), "invoice_number": "DUP"})


async def test_create_exact_cross_entity(db, user):
    """跨主体：同发票号在另一主体也拦截。"""
    e1 = await _ent(db, user, "E1"); e2 = await _ent(db, user, "E2")
    await _mk(db, user, str(e1.id), invoice_number="DUP")
    with pytest.raises(ValueError):
        await ts.create_ticket(db, user, {"entity_id": str(e2.id), "amount": "10.00", "expense_date": datetime(2026, 1, 1), "invoice_number": "DUP"})


async def test_create_similar_blocked_without_confirm(db, user):
    ent = await _ent(db, user)
    await _mk(db, user, str(ent.id), amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    with pytest.raises(ValueError):
        await ts.create_ticket(db, user, {"entity_id": str(ent.id), "amount": "99.00", "expense_date": datetime(2026, 1, 1), "category": "transport"})


async def test_create_similar_allowed_with_confirm(db, user):
    ent = await _ent(db, user)
    await _mk(db, user, str(ent.id), amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    t = await ts.create_ticket(db, user, {"entity_id": str(ent.id), "amount": "99.00", "expense_date": datetime(2026, 1, 1), "category": "transport", "duplicate_confirmed": True})
    assert t is not None


# === duplicate-check 接口 ===
async def test_dup_check_exact(db, user):
    ent = await _ent(db, user)
    await _mk(db, user, str(ent.id), invoice_number="DUP")
    assert (await ts.duplicate_check(db, user, {"invoice_number": "DUP"}))["level"] == "exact"


async def test_dup_check_none(db, user):
    assert (await ts.duplicate_check(db, user, {"invoice_number": "NOEXIST"}))["level"] is None


# === 状态机 ===
async def test_change_status_legal(db, user):
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), status="unreimbursed")
    assert (await ts.change_status(db, user, str(t.id), "reimbursed")).status == "reimbursed"


async def test_change_status_illegal(db, user):
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), status="reimbursed")
    with pytest.raises(ValueError):
        await ts.change_status(db, user, str(t.id), "exported")


async def test_change_status_reject_exported(db, user):
    """普通接口拒绝 exported（仅导出流程）。"""
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), status="unreimbursed")
    with pytest.raises(ValueError):
        await ts.change_status(db, user, str(t.id), "exported")


async def test_change_status_voided_resets_exported_at(db, user):
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), status="exported", exported_at=datetime(2026, 1, 1))
    assert (await ts.change_status(db, user, str(t.id), "voided")).exported_at is None


# === 软删 + 黑名单 ===
async def test_delete_ticket_blacklist(db, user):
    ent = await _ent(db, user)
    t = await _mk(db, user, str(ent.id), invoice_number="INV1")
    assert await ts.delete_ticket(db, user, str(t.id)) is True
    await db.refresh(t)
    assert t.deleted_at is not None
    bl = (await db.execute(select(DuplicateBlacklist).where(DuplicateBlacklist.invoice_number == "INV1"))).scalars().all()
    assert len(bl) == 1


# === batch 原子 ===
async def test_batch_status_atomic(db, user):
    ent = await _ent(db, user)
    t1 = await _mk(db, user, str(ent.id), status="unreimbursed")
    t2 = await _mk(db, user, str(ent.id), status="voided")  # voided→reimbursed 非法
    result = await ts.batch_status(db, user, [str(t1.id), str(t2.id)], "reimbursed")
    assert result["failedCount"] >= 1
    await db.refresh(t1)
    assert t1.status == "unreimbursed"  # 原子回滚


async def test_batch_status_success(db, user):
    ent = await _ent(db, user)
    t1 = await _mk(db, user, str(ent.id), status="unreimbursed")
    t2 = await _mk(db, user, str(ent.id), status="unreimbursed")
    result = await ts.batch_status(db, user, [str(t1.id), str(t2.id)], "voided")
    assert result["successCount"] == 2


# === link-trip 跨主体 ===
async def test_link_trip_cross_entity_rejected(db, user):
    e1 = await _ent(db, user, "E1"); e2 = await _ent(db, user, "E2")
    trip = Trip(user_id=user, entity_id=str(e2.id), title="t", destination="d",
                start_date=datetime(2026, 1, 1), end_date=datetime(2026, 1, 2), trip_type="business")
    db.add(trip); await db.commit()
    t = await _mk(db, user, str(e1.id))  # ticket 属 e1
    with pytest.raises(ValueError):
        await ts.link_trip(db, user, str(t.id), str(trip.id))


async def test_link_trip_same_entity_ok(db, user):
    e1 = await _ent(db, user, "E1")
    trip = Trip(user_id=user, entity_id=str(e1.id), title="t", destination="d",
                start_date=datetime(2026, 1, 1), end_date=datetime(2026, 1, 2), trip_type="business")
    db.add(trip); await db.commit()
    t = await _mk(db, user, str(e1.id))
    linked = await ts.link_trip(db, user, str(t.id), str(trip.id))
    assert str(linked.trip_id) == str(trip.id)


# === route 集成（驼峰 JSON，schema 转 snake）===
async def test_route_create(client):
    r = await client.post("/api/v1/entities", json={"name": "E1"})
    ent_id = r.json()["data"]["id"]
    r2 = await client.post("/api/v1/tickets", json={"entityId": ent_id, "amount": "10.00", "expenseDate": "2026-01-01T00:00:00"})
    assert r2.status_code == 200 and r2.json()["data"]["amount"] == "10.00"
