"""entity 模块测试：service 层（CRUD + 级联删除）+ routes 集成（鉴权 + 驼峰）。"""
import pytest
from datetime import datetime
from sqlalchemy import select
from app.services import entity as es
from app.models.ticket import Ticket, ReimbursementEntity, Trip, DuplicateBlacklist


# === service 层 ===
async def test_create_entity(db, user):
    ent = await es.create_entity(db, user, {"name": "公司A", "entity_type": "company"})
    assert ent.name == "公司A" and ent.is_default == 0


async def test_list_auto_create_default(db, user):
    rows = await es.list_entities(db, user)
    assert len(rows) == 1 and rows[0].name == "默认" and rows[0].is_default == 1


async def test_list_order_default_first(db, user):
    await es.create_entity(db, user, {"name": "B"})
    await es.create_entity(db, user, {"name": "默认", "is_default": True})
    rows = await es.list_entities(db, user)
    assert rows[0].name == "默认"  # 默认排前


async def test_set_default_cancels_others(db, user):
    e1 = await es.create_entity(db, user, {"name": "A", "is_default": True})
    e2 = await es.create_entity(db, user, {"name": "B", "is_default": True})
    await db.refresh(e1)
    assert e1.is_default == 0 and e2.is_default == 1


async def test_update_entity(db, user):
    ent = await es.create_entity(db, user, {"name": "A"})
    updated = await es.update_entity(db, user, str(ent.id), {"name": "A2"})
    assert updated.name == "A2"


async def test_update_not_owned_returns_none(db, user):
    assert await es.update_entity(db, user, "nonexistent-uuid", {"name": "x"}) is None


async def test_delete_cascade(db, user):
    ent = await es.create_entity(db, user, {"name": "A"})
    ent_id = str(ent.id)
    t = Trip(user_id=user, entity_id=ent_id, title="t", destination="d",
             start_date=datetime(2026, 1, 1), end_date=datetime(2026, 1, 2), trip_type="business")
    tk = Ticket(user_id=user, entity_id=ent_id, amount=10, invoice_number="INV1")
    db.add_all([t, tk])
    await db.commit()
    await es.create_entity(db, user, {"name": "B"})  # 第二个主体，避免"仅1个"限制
    result = await es.delete_entity(db, user, ent_id)
    assert result["canDelete"] is True
    await db.refresh(ent); await db.refresh(t); await db.refresh(tk)
    assert ent.deleted_at is not None and t.deleted_at is not None and tk.deleted_at is not None
    bl = (await db.execute(select(DuplicateBlacklist).where(DuplicateBlacklist.invoice_number == "INV1"))).scalars().all()
    assert len(bl) == 1  # 派生黑名单


async def test_delete_last_rejected(db, user):
    ent = await es.create_entity(db, user, {"name": "仅一个"})
    result = await es.delete_entity(db, user, str(ent.id))
    assert result["canDelete"] is False and "保留" in result["reason"]


async def test_delete_with_reimbursed_rejected(db, user):
    ent = await es.create_entity(db, user, {"name": "A"})
    db.add(Ticket(user_id=user, entity_id=str(ent.id), amount=10, status="reimbursed"))
    await db.commit()
    await es.create_entity(db, user, {"name": "B"})
    result = await es.delete_entity(db, user, str(ent.id))
    assert result["canDelete"] is False


# === routes 集成（鉴权 + 驼峰）===
async def test_routes_list_with_auth(client):
    r = await client.get("/api/v1/entities")
    assert r.status_code == 200 and r.json()["code"] == 200
    assert len(r.json()["data"]) >= 1  # 自动建默认


async def test_routes_create_camelcase(client):
    r = await client.post("/api/v1/entities", json={"name": "测试主体", "entityType": "company"})
    assert r.status_code == 200
    d = r.json()["data"]
    assert d["name"] == "测试主体" and d["entityType"] == "company" and "userId" in d  # 驼峰
