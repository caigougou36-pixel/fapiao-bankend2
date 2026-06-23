"""sync 服务。bootstrap 全量 / changes 增量 / push 推送。

契约第 10 节 + 数据库设计.md Sync 语义。
- LWW 用 DB.updated_at 仲裁（删除优先）。
- 黑名单：前端不 push，后端从 Ticket 墓碑派生，bootstrap/changes 下发。
- 墓碑写 deleted_at 时同事务刷 updated_at（changes 游标硬约束）。
- push 整体一个事务（各 apply_pushed_change 只 flush，统一 commit）。
"""
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.ticket import Ticket
from app.models.trip import Trip
from app.models.reimbursement_entity import ReimbursementEntity
from app.models.duplicate_blacklist import DuplicateBlacklist
from app.services import entity as entity_service
from app.services import ticket as ticket_service
from app.services import trip as trip_service
from app.services import settings as settings_service
from app.utils.query import filter_visible
from app.schemas.sync import BlacklistDTO
from app.schemas.entity import EntityDTO
from app.schemas.ticket import TicketDTO
from app.schemas.trip import TripDTO
from app.schemas.settings import UserSettingsDTO

# 墓碑 type → model
MODEL_BY_TYPE = {
    "entity": ReimbursementEntity,
    "ticket": Ticket,
    "trip": Trip,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _naive(dt):
    """strip tz → naive（DB datetime 默认 naive，比较前统一，避免 aware/naive TypeError）。"""
    if dt is None:
        return None
    if isinstance(dt, datetime) and dt.tzinfo is not None:
        return dt.replace(tzinfo=None)
    return dt


def _strip_payload_datetimes(req: dict) -> dict:
    """集中 strip push payload 里所有 datetime 字段的 tz（实体/票据/出差/设置/墓碑）。"""
    for lst, fields in [
        ("entities", ["updated_at", "created_at"]),
        ("tickets", ["updated_at", "created_at", "expense_date"]),
        ("trips", ["updated_at", "created_at", "start_date", "end_date"]),
    ]:
        for item in req.get(lst, []):
            for f in fields:
                if f in item:
                    item[f] = _naive(item[f])
    if req.get("settings"):
        for f in ["updated_at", "created_at"]:
            if f in req["settings"]:
                req["settings"][f] = _naive(req["settings"][f])
    for tomb in req.get("deleted", []):
        if "deleted_at" in tomb:
            tomb["deleted_at"] = _naive(tomb["deleted_at"])
    return req


# ==================== bootstrap ====================
async def bootstrap(db: AsyncSession, user_id: str) -> dict:
    """全量拉取：可见数据 + 未过期黑名单 + 设置 + 全量墓碑（清理客户端孤儿）。"""
    now = _now()
    entities = await entity_service.list_all_by_user(db, user_id)
    tickets = await ticket_service.list_all_by_user(db, user_id)
    trips = await trip_service.list_all_by_user(db, user_id)
    blacklist = await _list_blacklist_active(db, user_id)
    settings = await settings_service.list_all_by_user(db, user_id)
    deleted = await _list_all_tombstones(db, user_id)
    return _pull_response(entities, tickets, trips, blacklist, settings, deleted, now)


# ==================== changes ====================
async def changes(db: AsyncSession, user_id: str, since: str | None) -> dict:
    """增量：updated_at > since（可见变更进各段，墓碑进 deleted 段）。hasMore 恒 false。"""
    now = _now()
    since_dt = _parse_since(since)
    entities = await _changes_visible(db, user_id, ReimbursementEntity, since_dt)
    tickets = await _changes_visible(db, user_id, Ticket, since_dt)
    trips = await _changes_visible(db, user_id, Trip, since_dt)
    blacklist = await _changes_blacklist(db, user_id, since_dt)
    settings = await _changes_settings(db, user_id, since_dt)
    deleted = await _list_tombstones_since(db, user_id, since_dt)
    return _pull_response(entities, tickets, trips, blacklist, settings, deleted, now)


# ==================== push ====================
async def push(db: AsyncSession, user_id: str, req: dict) -> dict:
    """推送变更（一个事务）：upsert + 墓碑 + LWW。返回 {serverTime, applied, conflicts}。"""
    _strip_payload_datetimes(req)  # strip datetime tz（DB naive，避免比较 TypeError）
    now = _now()
    applied = {"entities": 0, "tickets": 0, "trips": 0, "deleted": 0}
    for ent in req.get("entities", []):
        await entity_service.apply_pushed_change(db, user_id, ent)
        applied["entities"] += 1
    for t in req.get("tickets", []):
        await ticket_service.apply_pushed_change(db, user_id, t)
        applied["tickets"] += 1
    for tr in req.get("trips", []):
        await trip_service.apply_pushed_change(db, user_id, tr)
        applied["trips"] += 1
    if req.get("settings"):
        await settings_service.apply_pushed_change(db, user_id, req["settings"])
        applied["settings"] = 1
    for tomb in req.get("deleted", []):
        await _apply_tombstone(db, user_id, tomb)
        applied["deleted"] += 1
    await db.commit()  # 整体一个事务
    return {"serverTime": now, "applied": applied, "conflicts": []}


async def _apply_tombstone(db: AsyncSession, user_id: str, tomb: dict):
    """墓碑写入：UPDATE deleted_at=deletedAt + updated_at=NOW()（删除优先 + LWW）。
    Ticket 墓碑且 invoice_number 非空 → INSERT duplicate_blacklist（派生，1 年有效）。
    """
    ttype = tomb.get("type")
    tid = tomb.get("id")
    deleted_at = tomb.get("deleted_at")
    model_cls = MODEL_BY_TYPE.get(ttype)
    if not model_cls or not tid or not deleted_at:
        return
    existing = (await db.execute(
        select(model_cls).where(model_cls.id == tid, model_cls.user_id == user_id)
    )).scalar_one_or_none()
    if not existing:
        return  # 不存在的记录无法墓碑
    # 删除优先 + LWW：已删且 DB.updated_at >= deleted_at 则跳过
    if existing.deleted_at is not None and existing.updated_at and deleted_at <= existing.updated_at:
        return
    now = _now()
    existing.deleted_at = deleted_at
    existing.updated_at = now  # 同事务刷 updated_at（changes 游标硬约束）
    if ttype == "ticket" and existing.invoice_number:
        db.add(DuplicateBlacklist(
            user_id=user_id, entity_id=existing.entity_id,
            invoice_number=existing.invoice_number, source_ticket_id=tid,
            expires_at=now + timedelta(days=365),
        ))


# ==================== 辅助查询 ====================
async def _list_blacklist_active(db, user_id):
    """未过期黑名单（expires_at IS NULL OR > now）+ 可见。"""
    now = _now()
    stmt = select(DuplicateBlacklist).where(
        DuplicateBlacklist.user_id == user_id,
        DuplicateBlacklist.deleted_at.is_(None),
        (DuplicateBlacklist.expires_at.is_(None)) | (DuplicateBlacklist.expires_at > now),
    )
    return list((await db.execute(stmt)).scalars().all())


async def _list_all_tombstones(db, user_id):
    """全量墓碑（各表 deleted_at IS NOT NULL，无时间过滤）→ 供 bootstrap 清孤儿。"""
    tombs = []
    for ttype, model_cls in MODEL_BY_TYPE.items():
        rows = (await db.execute(
            select(model_cls).where(model_cls.user_id == user_id, model_cls.deleted_at.is_not(None))
        )).scalars().all()
        for r in rows:
            tombs.append({"type": ttype, "id": str(r.id), "deletedAt": r.deleted_at})
    return tombs


async def _list_tombstones_since(db, user_id, since_dt):
    """墓碑变更（deleted_at IS NOT NULL + updated_at > since）。"""
    tombs = []
    for ttype, model_cls in MODEL_BY_TYPE.items():
        stmt = select(model_cls).where(
            model_cls.user_id == user_id, model_cls.deleted_at.is_not(None)
        )
        if since_dt:
            stmt = stmt.where(model_cls.updated_at > since_dt)
        rows = (await db.execute(stmt)).scalars().all()
        for r in rows:
            tombs.append({"type": ttype, "id": str(r.id), "deletedAt": r.deleted_at})
    return tombs


async def _changes_visible(db, user_id, model_cls, since_dt):
    """可见变更（filter_visible + updated_at > since）。"""
    stmt = filter_visible(select(model_cls).where(model_cls.user_id == user_id), model_cls)
    if since_dt:
        stmt = stmt.where(model_cls.updated_at > since_dt)
    return list((await db.execute(stmt)).scalars().all())


async def _changes_blacklist(db, user_id, since_dt):
    """黑名单可见变更（deleted_at IS NULL + updated_at > since）。"""
    stmt = select(DuplicateBlacklist).where(
        DuplicateBlacklist.user_id == user_id, DuplicateBlacklist.deleted_at.is_(None)
    )
    if since_dt:
        stmt = stmt.where(DuplicateBlacklist.updated_at > since_dt)
    return list((await db.execute(stmt)).scalars().all())


async def _changes_settings(db, user_id, since_dt):
    s = await settings_service.get_settings(db, user_id)
    if not since_dt or (s.updated_at and s.updated_at > since_dt):
        return s
    return None


def _pull_response(entities, tickets, trips, blacklist, settings, deleted, now):
    return {
        "entities": [EntityDTO.from_model(e).model_dump(by_alias=True) for e in entities],
        "tickets": [TicketDTO.from_model(t).model_dump(by_alias=True) for t in tickets],
        "trips": [TripDTO.from_model(t).model_dump(by_alias=True) for t in trips],
        "blacklist": [BlacklistDTO.from_model(b).model_dump(by_alias=True) for b in blacklist],
        "settings": UserSettingsDTO.from_model(settings).model_dump(by_alias=True) if settings else None,
        "deleted": deleted,
        "serverTime": now,
        "hasMore": False,
    }


def _parse_since(since) -> datetime | None:
    if not since:
        return None
    if isinstance(since, datetime):
        return _naive(since)
    try:
        return _naive(datetime.fromisoformat(str(since).replace("Z", "+00:00")))
    except Exception:
        return None
