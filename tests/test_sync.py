"""sync 模块测试：bootstrap（空/数据/墓碑）/ changes（游标+墓碑）/ push（upsert+LWW+黑名单+settings）/ 跨用户隔离。

注：直接调 service 用 snake dict（route 经 schema model_dump(by_alias=False) 转 snake）。
"""
import pytest
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.services import sync as sync_service
from app.services import entity as entity_service
from app.services import ticket as ticket_service
from app.models.ticket import Ticket, ReimbursementEntity, DuplicateBlacklist
from app.models.user import User


async def _seed(db, user):
    """建 entity + 2 ticket，删 t2（产生墓碑 + 黑名单）。"""
    ent = await entity_service.create_entity(db, user, {"name": "E1"})
    t1 = await ticket_service.create_ticket(db, user, {"entity_id": str(ent.id), "amount": "10.00", "expense_date": datetime(2026, 1, 1)})
    t2 = await ticket_service.create_ticket(db, user, {"entity_id": str(ent.id), "amount": "20.00", "expense_date": datetime(2026, 1, 2), "invoice_number": "INV1"})
    await ticket_service.delete_ticket(db, user, str(t2.id))
    return ent, t1, t2


# === push invoice_url（Task 6：旧客户端兼容契约）===
async def test_apply_pushed_change_persists_invoice_url(db, user):
    ent = await entity_service.create_entity(db, user, {"name": "E1"})
    tid = "00000000-0000-0000-0000-0000000000bb"
    await ticket_service.apply_pushed_change(db, user, {
        "id": tid, "entity_id": str(ent.id), "amount": "0", "status": "pendingReceipt",
        "category": "other", "expense_date": datetime(2026, 7, 23),
        "invoice_url": "https://fp.example.com/x",
    })
    t = (await db.execute(select(Ticket).where(Ticket.id == tid))).scalar_one()
    assert t.invoice_url == "https://fp.example.com/x"


async def test_apply_pushed_change_keeps_old_invoice_url_when_missing(db, user):
    # 旧客户端兼容：第二次 push 不含 invoice_url → 保留原值，不覆盖 NULL
    ent = await entity_service.create_entity(db, user, {"name": "E1"})
    tid = "00000000-0000-0000-0000-0000000000bd"
    await ticket_service.apply_pushed_change(db, user, {
        "id": tid, "entity_id": str(ent.id), "amount": "0", "status": "pendingReceipt",
        "category": "other", "expense_date": datetime(2026, 7, 23),
        "invoice_url": "https://keep.example.com",
    })
    # 第二次 push（旧客户端，不含 invoice_url）
    await ticket_service.apply_pushed_change(db, user, {
        "id": tid, "entity_id": str(ent.id), "amount": "0", "status": "pendingReceipt",
        "category": "other", "expense_date": datetime(2026, 7, 23),
    })
    t = (await db.execute(select(Ticket).where(Ticket.id == tid))).scalar_one()
    assert t.invoice_url == "https://keep.example.com"   # 未被覆盖成 NULL


# === bootstrap ===
async def test_bootstrap_empty(db, user):
    r = await sync_service.bootstrap(db, user)
    assert r["serverTime"] and r["entities"] == [] and r["hasMore"] is False


async def test_bootstrap_with_data_and_tombstones(db, user):
    ent, t1, t2 = await _seed(db, user)
    r = await sync_service.bootstrap(db, user)
    assert len(r["entities"]) == 1 and len(r["tickets"]) == 1  # t1 可见，t2 墓碑不进 tickets
    assert len(r["blacklist"]) == 1  # t2 删除派生黑名单
    assert len(r["deleted"]) == 1 and r["deleted"][0]["id"] == str(t2.id)  # 全量墓碑


async def test_bootstrap_tombstone_format(db, user):
    ent, t1, t2 = await _seed(db, user)
    r = await sync_service.bootstrap(db, user)
    tomb = r["deleted"][0]
    assert tomb["type"] == "ticket" and tomb["deletedAt"] is not None


# === changes ===
async def test_changes_since_no_change(db, user):
    await _seed(db, user)
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    r = await sync_service.changes(db, user, future)
    assert r["entities"] == [] and r["deleted"] == []


async def test_changes_picks_up_tombstone(db, user):
    """墓碑因 updated_at 刷新被 changes 拉到（核心用例）。"""
    ent, t1, t2 = await _seed(db, user)
    past = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
    r = await sync_service.changes(db, user, past)
    deleted_ids = [t["id"] for t in r["deleted"]]
    assert str(t2.id) in deleted_ids


async def test_changes_server_time(db, user):
    r = await sync_service.changes(db, user, None)
    assert r["serverTime"] is not None and r["hasMore"] is False


# === push ===
async def test_push_upsert_entity(db, user):
    eid = "push-ent-001"
    r = await sync_service.push(db, user, {"device_id": "d1", "entities": [{
        "id": eid, "user_id": user, "name": "推送主体", "entity_type": "company",
        "theme_color": "#fff", "is_default": False,
        "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 1),
    }]})
    assert r["applied"]["entities"] == 1
    ent = (await db.execute(select(ReimbursementEntity).where(ReimbursementEntity.id == eid))).scalar_one()
    assert ent.name == "推送主体"


async def test_push_upsert_entity_with_invoice_fields(db, user):
    """push 即权威：7 开票字段无条件 upsert（含 nil，与 iOS applyRemoteChange 对称）。"""
    eid = "push-ent-inv-001"
    await sync_service.push(db, user, {"device_id": "d1", "entities": [{
        "id": eid, "user_id": user, "name": "推送主体", "entity_type": "company",
        "theme_color": "#fff", "is_default": False,
        "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 1),
        "invoice_title": "推送抬头", "tax_id": "91", "register_address": "推送地址",
        "register_phone": "010", "bank_name": "推送银行", "bank_account_number": "6225", "invoice_email": "p@a.com",
    }]})
    ent = (await db.execute(select(ReimbursementEntity).where(ReimbursementEntity.id == eid))).scalar_one()
    assert ent.invoice_title == "推送抬头"
    assert ent.tax_id == "91"
    assert ent.register_address == "推送地址"
    assert ent.bank_account_number == "6225"
    assert ent.invoice_email == "p@a.com"


async def test_push_ticket_tombstone_derives_blacklist(db, user):
    """push Ticket 墓碑 → 自动派生黑名单。"""
    ent = await entity_service.create_entity(db, user, {"name": "E"})
    tid = "push-tkt-001"
    await sync_service.push(db, user, {"device_id": "d1", "tickets": [{
        "id": tid, "user_id": user, "entity_id": str(ent.id), "amount": "10.00",
        "expense_date": datetime(2026, 1, 1), "invoice_number": "PUSH_INV",
        "status": "unreimbursed", "is_anomalous": False,
        "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 1),
    }]})
    await sync_service.push(db, user, {"device_id": "d1", "deleted": [
        {"type": "ticket", "id": tid, "deleted_at": datetime(2026, 1, 2)},
    ]})
    bl = (await db.execute(select(DuplicateBlacklist).where(DuplicateBlacklist.invoice_number == "PUSH_INV"))).scalars().all()
    assert len(bl) == 1


async def test_push_settings_overwrite(db, user):
    r = await sync_service.push(db, user, {"device_id": "d1", "settings": {
        "reminder_global_enabled": False, "updated_at": datetime(2026, 6, 1),
    }})
    assert r["applied"].get("settings") == 1


# === 跨用户隔离 ===
async def test_cross_user_isolation(db, user):
    """A 的数据 B 拉不到；B push 不进 A。"""
    b = User(phone="13900000002", nickname="B", status=1)
    db.add(b)
    await db.commit()
    b_id = str(b.id)
    await _seed(db, user)  # A 的数据
    r_b = await sync_service.bootstrap(db, b_id)
    assert r_b["entities"] == [] and r_b["tickets"] == []  # B 看不到 A
    # B push entity
    await sync_service.push(db, b_id, {"device_id": "d1", "entities": [{
        "id": "b-ent", "user_id": b_id, "name": "B主体", "entity_type": "personal",
        "theme_color": "#000", "is_default": False,
        "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 1),
    }]})
    r_a = await sync_service.bootstrap(db, user)
    assert all(e["id"] != "b-ent" for e in r_a["entities"])  # A 看不到 B


# === route 集成 ===
async def test_route_bootstrap(client):
    r = await client.get("/api/v1/sync/bootstrap")
    assert r.status_code == 200 and r.json()["code"] == 200
    assert "serverTime" in r.json()["data"]


async def test_route_push_entity_invoice_fields(client):
    """路由层契约：驼峰完整 SyncPushRequest（deviceId 必填、无 blacklist、7 开票字段）。"""
    r = await client.post("/api/v1/sync/push", json={
        "deviceId": "route-d1",
        "entities": [{
            "id": "route-ent-inv-001", "userId": "any", "name": "路由主体", "entityType": "company",
            "themeColor": "#fff", "isDefault": False,
            "createdAt": "2026-01-01T00:00:00", "updatedAt": "2026-01-01T00:00:00",
            "invoiceTitle": "路由抬头", "taxId": "91",
            "registerAddress": "路由地址", "registerPhone": "010",
            "bankName": "路由银行", "bankAccountNumber": "6225", "invoiceEmail": "r@a.com",
        }],
        "tickets": [], "trips": [], "settings": None,
    })
    assert r.status_code == 200 and r.json()["code"] == 200
    assert r.json()["data"]["applied"]["entities"] == 1


# === 新旧客户端字段兼容（未传保留 / 显式 null 清空 / 值覆盖）===
async def test_push_old_client_preserves_invoice_fields(db, user):
    """旧客户端 push（不含 7 字段）→ update 保留原值（apply_pushed_change 用 if field in payload）。"""
    ent = await entity_service.create_entity(db, user, {"name": "E", "tax_id": "91", "invoice_title": "T"})
    await sync_service.push(db, user, {"device_id": "d1", "entities": [{
        "id": str(ent.id), "user_id": user, "name": "E2", "entity_type": "personal",
        "theme_color": "#abc", "is_default": False,
        "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 2),
        # 不含 7 开票字段（旧客户端）
    }]})
    await db.refresh(ent)
    assert ent.name == "E2"            # name 更新
    assert ent.tax_id == "91"          # 未传 → 保留
    assert ent.invoice_title == "T"    # 未传 → 保留


async def test_push_explicit_null_clears_invoice_field(db, user):
    """新客户端显式 null → 清空（payload 含 tax_id=None）。"""
    ent = await entity_service.create_entity(db, user, {"name": "E", "tax_id": "91"})
    await sync_service.push(db, user, {"device_id": "d1", "entities": [{
        "id": str(ent.id), "user_id": user, "name": "E", "entity_type": "personal",
        "theme_color": "#abc", "is_default": False,
        "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 2),
        "tax_id": None,   # 显式 null → 清空
    }]})
    await db.refresh(ent)
    assert ent.tax_id is None


async def test_push_new_value_overwrites_invoice_field(db, user):
    """新客户端新值 → 覆盖。"""
    ent = await entity_service.create_entity(db, user, {"name": "E", "tax_id": "91"})
    await sync_service.push(db, user, {"device_id": "d1", "entities": [{
        "id": str(ent.id), "user_id": user, "name": "E", "entity_type": "personal",
        "theme_color": "#abc", "is_default": False,
        "created_at": datetime(2026, 1, 1), "updated_at": datetime(2026, 1, 2),
        "tax_id": "92",   # 新值 → 覆盖
    }]})
    await db.refresh(ent)
    assert ent.tax_id == "92"


async def test_route_push_exclude_unset_preserves_unset(client, db, user):
    """路由层 exclude_unset 递归：JSON 不含 taxId 的 push 不清空已有值（驼峰→snake，未传保留）。"""
    ent = await entity_service.create_entity(db, user, {"name": "E", "tax_id": "91"})
    r = await client.post("/api/v1/sync/push", json={
        "deviceId": "d1",
        "entities": [{
            "id": str(ent.id), "userId": user, "name": "E2", "entityType": "personal",
            "themeColor": "#abc", "isDefault": False,
            "createdAt": "2026-01-01T00:00:00", "updatedAt": "2026-01-02T00:00:00",
            # 不含 invoiceTitle/taxId（旧客户端 / 未传）
        }],
        "tickets": [], "trips": [], "settings": None,
    })
    assert r.status_code == 200
    r2 = await client.get("/api/v1/sync/bootstrap")
    e = next(x for x in r2.json()["data"]["entities"] if x["id"] == str(ent.id))
    assert e["name"] == "E2"
    assert e["taxId"] == "91"          # 未传 → 保留（路由 exclude_unset 递归生效）
