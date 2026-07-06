"""出差服务。CRUD + 删除票据保护（已导出/已报销强制保留）+ 选择性删除。

契约 §Trip 删除级联：
- 已导出/已报销票据：解除 trip 关联（trip_id=NULL），强制保留
- ticketIdsToDelete 票据：墓碑 + 派生黑名单
- 其余保留票据：解除 trip 关联
- 校验：已导出/已报销票据不能出现在 ticketIdsToDelete
"""
import json
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.trip import Trip
from app.models.ticket import Ticket
from app.models.duplicate_blacklist import DuplicateBlacklist
from app.utils.query import filter_visible, paginate

LOCKED_STATUSES = ["exported", "reimbursed"]


async def list_trips(db: AsyncSession, user_id: str, filters: dict):
    stmt = filter_visible(select(Trip).where(Trip.user_id == user_id), Trip)
    if filters.get("entity_id"):
        stmt = stmt.where(Trip.entity_id == filters["entity_id"])
    if filters.get("start_date"):
        stmt = stmt.where(Trip.start_date >= filters["start_date"])
    if filters.get("end_date"):
        stmt = stmt.where(Trip.end_date <= filters["end_date"])
    stmt = stmt.order_by(Trip.start_date.desc())
    return await paginate(db, stmt, filters.get("page", 1), filters.get("page_size", 20))


async def create_trip(db: AsyncSession, user_id: str, data: dict) -> Trip:
    trip = Trip(
        user_id=user_id, entity_id=data["entity_id"], trip_type=data.get("trip_type") or "business",
        title=data["title"], destination=data.get("destination"),
        start_date=data.get("start_date"), end_date=data.get("end_date"),
        company=data.get("company"), has_budget=1 if data.get("has_budget") else 0,
        budget_items=json.dumps(data["budget_items"]) if data.get("budget_items") else None,
        notes=data.get("notes"),
        calendar_event_id=data.get("calendar_event_id"), reminder_id=data.get("reminder_id"),
    )
    db.add(trip)
    await db.commit()
    await db.refresh(trip)
    return trip


async def get_trip(db: AsyncSession, user_id: str, trip_id: str):
    stmt = filter_visible(select(Trip).where(Trip.id == trip_id, Trip.user_id == user_id), Trip)
    return (await db.execute(stmt)).scalar_one_or_none()


async def update_trip(db: AsyncSession, user_id: str, trip_id: str, data: dict):
    trip = await get_trip(db, user_id, trip_id)
    if not trip:
        return None
    for f in ["title", "destination", "company", "notes", "calendar_event_id", "reminder_id"]:
        if data.get(f) is not None:
            setattr(trip, f, data[f])
    if data.get("start_date") is not None:
        trip.start_date = data["start_date"]
    if data.get("end_date") is not None:
        trip.end_date = data["end_date"]
    if data.get("has_budget") is not None:
        trip.has_budget = 1 if data["has_budget"] else 0
    if data.get("budget_items") is not None:
        trip.budget_items = json.dumps(data["budget_items"])
    await db.commit()
    await db.refresh(trip)
    return trip


async def delete_trip(db: AsyncSession, user_id: str, trip_id: str, ticket_ids_to_delete=None):
    """删除出差（票据保护 + 选择性删除）。返回 {retainedCount, deletedCount}；不存在返回 None。"""
    trip = await get_trip(db, user_id, trip_id)
    if not trip:
        return None
    ticket_ids_to_delete = ticket_ids_to_delete or []
    tickets = list((await db.execute(
        filter_visible(select(Ticket).where(Ticket.trip_id == trip_id, Ticket.user_id == user_id), Ticket)
    )).scalars().all())
    # 校验：已导出/已报销票据不能在删除列表
    locked_in_delete = [t for t in tickets
                        if str(t.id) in ticket_ids_to_delete and t.status in LOCKED_STATUSES]
    if locked_in_delete:
        raise ValueError("已导出/已报销的票据不可删除，请从删除列表移除")

    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=365)
    retained, deleted = 0, 0
    for t in tickets:
        if str(t.id) in ticket_ids_to_delete:
            t.deleted_at = now
            t.updated_at = now
            t.trip_id = None
            if t.invoice_number:
                db.add(DuplicateBlacklist(
                    user_id=user_id, entity_id=t.entity_id,
                    invoice_number=t.invoice_number, source_ticket_id=t.id, expires_at=expire,
                ))
            deleted += 1
        else:
            t.trip_id = None
            t.updated_at = now
            retained += 1
    await db.execute(update(Trip).where(Trip.id == trip_id).values(deleted_at=now, updated_at=now))
    await db.commit()
    return {"retainedCount": retained, "deletedCount": deleted}


async def get_trip_tickets(db: AsyncSession, user_id: str, trip_id: str):
    stmt = filter_visible(
        select(Ticket).where(Ticket.trip_id == trip_id, Ticket.user_id == user_id), Ticket
    )
    return list((await db.execute(stmt)).scalars().all())


# ===== sync 协议（契约第 10 节）=====
async def list_all_by_user(db: AsyncSession, user_id: str):
    """sync bootstrap 用：拉用户全部可见出差（deleted_at IS NULL）。"""
    stmt = filter_visible(select(Trip).where(Trip.user_id == user_id), Trip)
    return list((await db.execute(stmt)).scalars().all())


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc)
    import time as _t
    local_tz = timezone(timedelta(seconds=-(_t.altzone if _t.daylight else _t.timezone)))
    return dt.replace(tzinfo=local_tz).astimezone(timezone.utc)


async def apply_pushed_change(db: AsyncSession, user_id: str, payload: dict):
    """sync push 用：upsert by (user_id, id)，LWW（删除优先 + updated_at 新者胜）。不 commit。"""
    tid = payload["id"]
    existing = (await db.execute(
        select(Trip).where(Trip.id == tid, Trip.user_id == user_id)
    )).scalar_one_or_none()
    payload_updated = payload.get("updated_at")
    if existing:
        if existing.deleted_at is not None:
            return existing
        if payload_updated and existing.updated_at:
            if _to_utc(payload_updated) < _to_utc(existing.updated_at):
                return existing
        for f in ["title", "destination", "company", "notes", "calendar_event_id", "reminder_id"]:
            if payload.get(f) is not None:
                setattr(existing, f, payload[f])
        if payload.get("start_date") is not None:
            existing.start_date = payload["start_date"]
        if payload.get("end_date") is not None:
            existing.end_date = payload["end_date"]
        if payload.get("has_budget") is not None:
            existing.has_budget = 1 if payload["has_budget"] else 0
        if payload.get("budget_items") is not None:
            existing.budget_items = json.dumps(payload["budget_items"])
    else:
        existing = Trip(
            id=tid, user_id=user_id, entity_id=payload["entity_id"],
            trip_type=payload.get("trip_type") or "business",
            title=payload.get("title", ""), destination=payload.get("destination"),
            start_date=payload.get("start_date"), end_date=payload.get("end_date"),
            company=payload.get("company"), has_budget=1 if payload.get("has_budget") else 0,
            budget_items=json.dumps(payload["budget_items"]) if payload.get("budget_items") else None,
            notes=payload.get("notes"),
            calendar_event_id=payload.get("calendar_event_id"), reminder_id=payload.get("reminder_id"),
        )
        db.add(existing)
    await db.flush()
    return existing
