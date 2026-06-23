"""trip 模块测试：CRUD + tripStatus 计算 + 删除票据保护 + 选择性删除。"""
import pytest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select
from app.services import trip as tps
from app.services import entity as es
from app.schemas.trip import calc_trip_status
from app.models.trip import Trip
from app.models.ticket import Ticket, DuplicateBlacklist


async def _ent(db, user, name="E1"):
    return await es.create_entity(db, user, {"name": name})


async def _mk_trip(db, user, ent_id, **kw):
    defaults = dict(user_id=user, entity_id=ent_id, title="出差", destination="北京",
                    start_date=datetime(2026, 1, 1), end_date=datetime(2026, 1, 5), trip_type="business")
    defaults.update(kw)
    tr = Trip(**defaults)
    db.add(tr); await db.commit()
    return tr


# === tripStatus 计算 ===
def test_trip_status_upcoming():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    class T: pass
    tr = T(); tr.start_date = now + timedelta(days=10); tr.end_date = now + timedelta(days=20)
    assert calc_trip_status(tr) == "upcoming"


def test_trip_status_ongoing():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    class T: pass
    tr = T(); tr.start_date = now - timedelta(days=1); tr.end_date = now + timedelta(days=1)
    assert calc_trip_status(tr) == "ongoing"


def test_trip_status_completed():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    class T: pass
    tr = T(); tr.start_date = now - timedelta(days=20); tr.end_date = now - timedelta(days=10)
    assert calc_trip_status(tr) == "completed"


# === CRUD ===
async def test_create_trip(db, user):
    ent = await _ent(db, user)
    tr = await tps.create_trip(db, user, {"entity_id": str(ent.id), "title": "出差", "destination": "北京",
                                          "start_date": datetime(2026, 1, 1), "end_date": datetime(2026, 1, 5)})
    assert tr.title == "出差"


async def test_update_trip(db, user):
    ent = await _ent(db, user)
    tr = await _mk_trip(db, user, str(ent.id))
    updated = await tps.update_trip(db, user, str(tr.id), {"title": "出差2"})
    assert updated.title == "出差2"


async def test_update_trip_not_owned(db, user):
    assert await tps.update_trip(db, user, "nonexistent", {"title": "x"}) is None


# === 删除票据保护 ===
async def test_delete_retain_locked_tickets(db, user):
    """已导出票据：解除 trip 关联，强制保留（不删）。"""
    ent = await _ent(db, user)
    tr = await _mk_trip(db, user, str(ent.id))
    db.add(Ticket(user_id=user, entity_id=str(ent.id), trip_id=str(tr.id), amount=10, status="exported"))
    await db.commit()
    result = await tps.delete_trip(db, user, str(tr.id))
    assert result["retainedCount"] == 1 and result["deletedCount"] == 0


async def test_delete_selective_delete(db, user):
    """ticketIdsToDelete 中的未锁定票据：墓碑 + 黑名单。"""
    ent = await _ent(db, user)
    tr = await _mk_trip(db, user, str(ent.id))
    t = Ticket(user_id=user, entity_id=str(ent.id), trip_id=str(tr.id), amount=10, status="unreimbursed", invoice_number="INV1")
    db.add(t); await db.commit()
    result = await tps.delete_trip(db, user, str(tr.id), [str(t.id)])
    assert result["deletedCount"] == 1
    await db.refresh(t)
    assert t.deleted_at is not None
    bl = (await db.execute(select(DuplicateBlacklist).where(DuplicateBlacklist.invoice_number == "INV1"))).scalars().all()
    assert len(bl) == 1


async def test_delete_reject_locked_in_delete_list(db, user):
    """已导出票据不能在 ticketIdsToDelete。"""
    ent = await _ent(db, user)
    tr = await _mk_trip(db, user, str(ent.id))
    t = Ticket(user_id=user, entity_id=str(ent.id), trip_id=str(tr.id), amount=10, status="exported")
    db.add(t); await db.commit()
    with pytest.raises(ValueError):
        await tps.delete_trip(db, user, str(tr.id), [str(t.id)])


# === get_trip_tickets ===
async def test_get_trip_tickets(db, user):
    ent = await _ent(db, user)
    tr = await _mk_trip(db, user, str(ent.id))
    db.add(Ticket(user_id=user, entity_id=str(ent.id), trip_id=str(tr.id), amount=10, status="unreimbursed"))
    await db.commit()
    rows = await tps.get_trip_tickets(db, user, str(tr.id))
    assert len(rows) == 1


# === route 集成 ===
async def test_route_create(client):
    r = await client.post("/api/v1/entities", json={"name": "E1"})
    ent_id = r.json()["data"]["id"]
    r2 = await client.post("/api/v1/trips", json={"entityId": ent_id, "title": "出差", "destination": "北京",
                                                  "startDate": "2026-01-01T00:00:00", "endDate": "2026-01-05T00:00:00"})
    assert r2.status_code == 200 and r2.json()["data"]["title"] == "出差"
    assert r2.json()["data"]["tripStatus"] in ("upcoming", "ongoing", "completed")
