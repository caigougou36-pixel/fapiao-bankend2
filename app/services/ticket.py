"""票据服务。CRUD + 查重三级（exact>blacklist>similar，跨主体）+ 状态机 + batch + link-trip。

FOUNDATION §2.2 状态机（can_transition 守护）；§五 查重跨主体。
普通 status 接口拒绝 exported（仅导出流程触发）。
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.ticket import Ticket
from app.models.trip import Trip
from app.models.duplicate_blacklist import DuplicateBlacklist
from app.utils.query import filter_visible, paginate
from app.utils.enum_mapping import validate_ticket_status, validate_expense_category, can_transition
from app.services.duplicate import find_exact_duplicate, find_fuzzy_duplicates, find_blacklist_match
from app.schemas.ticket import TicketDTO


# ===== 查重（create + duplicate_check 共用）=====
async def _check_duplicates(db, user_id, invoice_number, amount=None, expense_date=None, category=None):
    """三级查重（跨主体）。返回 (level, conflicts, blacklist_info)。"""
    if invoice_number:
        exact = await find_exact_duplicate(db, Ticket, user_id, invoice_number)
        if exact:
            return "exact", exact, None
        bl = await find_blacklist_match(db, DuplicateBlacklist, user_id, invoice_number)
        if bl:
            return "blacklist", None, {"deletedAt": bl[0].expires_at, "entityId": bl[0].entity_id}
    if amount and expense_date and category:
        similar = await find_fuzzy_duplicates(db, Ticket, user_id, Decimal(str(amount)), expense_date, category)
        if similar:
            return "similar", similar, None
    return None, None, None


async def duplicate_check(db, user_id, data: dict) -> dict:
    level, conflicts, bl_info = await _check_duplicates(
        db, user_id, data.get("invoice_number"),
        data.get("amount"), data.get("expense_date"), data.get("category"),
    )
    msg = {"exact": "发票号已存在", "blacklist": "该发票号在黑名单中", "similar": "存在疑似重复票据"}.get(level)
    return {
        "level": level,
        "conflicts": [TicketDTO.from_model(c).model_dump(by_alias=True) for c in conflicts] if conflicts else None,
        "blacklistInfo": bl_info,
        "message": msg,
    }


# ===== 列表 =====
async def list_tickets(db, user_id, filters: dict):
    stmt = filter_visible(select(Ticket).where(Ticket.user_id == user_id), Ticket)
    if filters.get("entity_id"):
        stmt = stmt.where(Ticket.entity_id == filters["entity_id"])
    if filters.get("status"):
        stmt = stmt.where(Ticket.status.in_(filters["status"]))
    if filters.get("category"):
        stmt = stmt.where(Ticket.category == filters["category"])
    if filters.get("trip_id"):
        stmt = stmt.where(Ticket.trip_id == filters["trip_id"])
    if filters.get("keyword"):
        kw = f"%{filters['keyword']}%"
        stmt = stmt.where(or_(Ticket.merchant_name.like(kw), Ticket.notes.like(kw)))
    stmt = stmt.order_by(Ticket.expense_date.desc(), Ticket.created_at.desc())
    return await paginate(db, stmt, filters.get("page", 1), filters.get("page_size", 20))


# ===== CRUD =====
async def create_ticket(db, user_id, data: dict) -> Ticket:
    amount = Decimal(str(data["amount"]))
    if amount <= 0:
        raise ValueError("金额必须大于 0")
    level, _, _ = await _check_duplicates(
        db, user_id, data.get("invoice_number"),
        data.get("amount"), data.get("expense_date"), data.get("category"),
    )
    if level == "exact":
        raise ValueError("发票号已存在")
    if level and not data.get("duplicate_confirmed"):
        raise ValueError({"blacklist": "该发票号在黑名单中", "similar": "存在疑似重复票据"}[level])
    status = validate_ticket_status(data.get("status") or "unreimbursed")
    category = validate_expense_category(data.get("category") or "other")
    t = Ticket(
        user_id=user_id, entity_id=data["entity_id"], trip_id=data.get("trip_id"),
        invoice_number=data.get("invoice_number"), amount=amount,
        original_amount=Decimal(str(data["original_amount"])) if data.get("original_amount") else None,
        expense_date=data.get("expense_date"), merchant_name=data.get("merchant_name"),
        category=category, status=status, images=data.get("images"),
        notes=data.get("notes"), source_record_id=data.get("source_record_id"),
    )
    db.add(t)
    await db.commit()
    await db.refresh(t)
    return t


async def get_ticket(db, user_id, ticket_id):
    stmt = filter_visible(select(Ticket).where(Ticket.id == ticket_id, Ticket.user_id == user_id), Ticket)
    return (await db.execute(stmt)).scalar_one_or_none()


async def update_ticket(db, user_id, ticket_id, data: dict):
    t = await get_ticket(db, user_id, ticket_id)
    if not t:
        return None
    new_inv = data.get("invoice_number")
    if new_inv and new_inv != t.invoice_number:
        level, _, _ = await _check_duplicates(db, user_id, new_inv)
        if level == "exact":
            raise ValueError("发票号已存在")
        t.invoice_number = new_inv
    if data.get("amount") is not None:
        amt = Decimal(str(data["amount"]))
        if amt <= 0:
            raise ValueError("金额必须大于 0")
        t.amount = amt
    if data.get("expense_date") is not None:
        t.expense_date = data["expense_date"]
    if data.get("merchant_name") is not None:
        t.merchant_name = data["merchant_name"]
    if data.get("category") is not None:
        t.category = validate_expense_category(data["category"])
    if data.get("images") is not None:
        t.images = data["images"]
    if data.get("notes") is not None:
        t.notes = data["notes"]
    if data.get("trip_id") is not None:
        t.trip_id = data["trip_id"]
    if data.get("original_amount") is not None:
        t.original_amount = Decimal(str(data["original_amount"]))
    if data.get("source_record_id") is not None:
        t.source_record_id = data["source_record_id"]
    await db.commit()
    await db.refresh(t)
    return t


async def delete_ticket(db, user_id, ticket_id) -> bool:
    t = await get_ticket(db, user_id, ticket_id)
    if not t:
        return False
    now = datetime.now(timezone.utc)
    t.deleted_at = now
    t.updated_at = now
    if t.invoice_number:
        db.add(DuplicateBlacklist(
            user_id=user_id, entity_id=t.entity_id,
            invoice_number=t.invoice_number, source_ticket_id=t.id,
            expires_at=now + timedelta(days=365),
        ))
    await db.commit()
    return True


# ===== 状态机 =====
async def change_status(db, user_id, ticket_id, new_status: str):
    t = await get_ticket(db, user_id, ticket_id)
    if not t:
        return None
    new_status = validate_ticket_status(new_status)
    if new_status == "exported":
        raise ValueError("exported 状态仅由导出流程触发，不可手动设置")
    old = t.status
    if not can_transition(old, new_status):
        raise ValueError(f"非法状态转换：{old} → {new_status}")
    now = datetime.now(timezone.utc)
    t.status = new_status
    t.status_changed_at = now
    if new_status == "voided":
        t.exported_at = None
    elif new_status == "unreimbursed" and old == "voided":
        t.exported_at = None
    # unreimbursed 从 exported/reimbursed 保留 exported_at；其他不动
    await db.commit()
    await db.refresh(t)
    return t


async def batch_status(db, user_id, ticket_ids: list, new_status: str) -> dict:
    new_status = validate_ticket_status(new_status)
    stmt = filter_visible(
        select(Ticket).where(Ticket.id.in_(ticket_ids), Ticket.user_id == user_id), Ticket
    )
    tickets = list((await db.execute(stmt)).scalars().all())
    found_ids = {str(t.id) for t in tickets}
    failures = [{"id": tid, "reason": "不存在或无权限"} for tid in ticket_ids if tid not in found_ids]
    for t in tickets:
        if not can_transition(t.status, new_status):
            failures.append({"id": str(t.id), "reason": f"非法转换 {t.status}→{new_status}"})
    if failures:
        return {"successCount": 0, "failedCount": len(failures), "failures": failures}
    now = datetime.now(timezone.utc)
    for t in tickets:
        t.status = new_status
        t.status_changed_at = now
    await db.commit()
    return {"successCount": len(tickets), "failedCount": 0, "failures": []}


# ===== link-trip =====
async def link_trip(db, user_id, ticket_id, trip_id):
    t = await get_ticket(db, user_id, ticket_id)
    if not t:
        return None
    if trip_id:
        trip = (await db.execute(
            select(Trip).where(Trip.id == trip_id, Trip.user_id == user_id, Trip.deleted_at.is_(None))
        )).scalar_one_or_none()
        if not trip:
            raise ValueError("出差不存在")
        if t.entity_id != trip.entity_id:
            raise ValueError("跨主体关联禁止：票据与出差必须属于同一报销主体")
        t.trip_id = trip_id
    else:
        t.trip_id = None
    await db.commit()
    await db.refresh(t)
    return t


# ===== sync 协议（契约第 10 节）=====
async def list_all_by_user(db, user_id):
    """sync bootstrap 用：拉用户全部可见票据（deleted_at IS NULL）。"""
    stmt = filter_visible(select(Ticket).where(Ticket.user_id == user_id), Ticket)
    return list((await db.execute(stmt)).scalars().all())


def _to_utc(dt: datetime) -> datetime:
    """统一 aware UTC。aware 直接转 UTC；naive 按 server local 时区转 UTC（DB 存的是 server local）。
    解决 iOS push UTC aware vs backend DB naive server-local 的时区不一致（8h 误判）。"""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc)
    import time as _t
    local_tz = timezone(timedelta(seconds=-(_t.altzone if _t.daylight else _t.timezone)))
    return dt.replace(tzinfo=local_tz).astimezone(timezone.utc)


async def apply_pushed_change(db, user_id, payload: dict):
    """sync push 用：upsert by (user_id, id)，LWW（删除优先 + updated_at 新者胜）。不 commit。
    图片只存 remoteURL != nil 的项（pending/failed 是前端本地态，后端忽略）。
    """
    tid = payload["id"]
    existing = (await db.execute(
        select(Ticket).where(Ticket.id == tid, Ticket.user_id == user_id)
    )).scalar_one_or_none()
    payload_updated = payload.get("updated_at")
    images = payload.get("images")
    if images:
        images = [img for img in images if isinstance(img, dict) and img.get("remoteURL")]
    if existing:
        if existing.deleted_at is not None:
            return existing  # 删除优先
        # LWW：统一 aware UTC 比较（iOS push UTC aware vs DB naive server-local，避免 8h 时区误判）
        if payload_updated and existing.updated_at:
            if _to_utc(payload_updated) < _to_utc(existing.updated_at):
                return existing  # DB 更新（LWW）
        for f in ["invoice_number", "merchant_name", "notes", "source_record_id", "category", "status"]:
            if payload.get(f) is not None:
                setattr(existing, f, payload[f])
        if payload.get("amount") is not None:
            existing.amount = Decimal(str(payload["amount"]))
        if payload.get("original_amount") is not None:
            existing.original_amount = Decimal(str(payload["original_amount"]))
        if payload.get("expense_date") is not None:
            existing.expense_date = payload["expense_date"]
        if payload.get("trip_id") is not None:
            existing.trip_id = payload["trip_id"]
        if images is not None:
            existing.images = images
    else:
        existing = Ticket(
            id=tid, user_id=user_id, entity_id=payload["entity_id"],
            trip_id=payload.get("trip_id"), invoice_number=payload.get("invoice_number"),
            amount=Decimal(str(payload.get("amount", "0"))),
            original_amount=Decimal(str(payload["original_amount"])) if payload.get("original_amount") else None,
            expense_date=payload.get("expense_date"), merchant_name=payload.get("merchant_name"),
            category=payload.get("category") or "other", status=payload.get("status") or "unreimbursed",
            images=images, notes=payload.get("notes"), source_record_id=payload.get("source_record_id"),
        )
        db.add(existing)
    await db.flush()
    return existing
