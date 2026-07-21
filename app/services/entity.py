"""报销主体服务。CRUD + check-delete + 删除级联（墓碑 + 派生黑名单）。

FOUNDATION §4.2 删除保护：
- 仅剩 1 个主体不可删
- 有已导出(exported)/已报销(reimbursed)票据不可删
- 可删时级联：entity 墓碑 + 关联 trips/tickets 墓碑 + 票据发票号派生黑名单（1 年）
"""
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.reimbursement_entity import ReimbursementEntity
from app.models.ticket import Ticket
from app.models.trip import Trip
from app.models.duplicate_blacklist import DuplicateBlacklist
from app.utils.query import filter_visible


async def list_entities(db: AsyncSession, user_id: str):
    """列出用户所有主体（deleted_at IS NULL）。无则自动建默认。"""
    stmt = filter_visible(
        select(ReimbursementEntity).where(ReimbursementEntity.user_id == user_id),
        ReimbursementEntity,
    ).order_by(ReimbursementEntity.is_default.desc(), ReimbursementEntity.created_at.asc())
    rows = list((await db.execute(stmt)).scalars().all())
    if not rows:
        ent = await create_entity(db, user_id, {"name": "默认", "entity_type": "personal", "is_default": True})
        rows = [ent]
    return rows


async def create_entity(db: AsyncSession, user_id: str, data: dict) -> ReimbursementEntity:
    """创建主体。is_default=True 时取消其他默认。"""
    if data.get("is_default"):
        await _clear_other_defaults(db, user_id)
    ent = ReimbursementEntity(
        user_id=user_id,
        name=data["name"],
        entity_type=data.get("entity_type") or "personal",
        theme_color=data.get("theme_color") or "#d4919a",
        is_default=1 if data.get("is_default") else 0,
        invoice_title=data.get("invoice_title"),
        tax_id=data.get("tax_id"),
        register_address=data.get("register_address"),
        register_phone=data.get("register_phone"),
        bank_name=data.get("bank_name"),
        bank_account_number=data.get("bank_account_number"),
        invoice_email=data.get("invoice_email"),
    )
    db.add(ent)
    await db.commit()
    await db.refresh(ent)
    return ent


async def update_entity(db: AsyncSession, user_id: str, entity_id: str, data: dict):
    """更新主体（PATCH）。is_default=True 时取消其他默认。不存在/不归属返回 None。"""
    ent = await _get_owned(db, user_id, entity_id)
    if not ent:
        return None
    if data.get("is_default") and not ent.is_default:
        await _clear_other_defaults(db, user_id)
        ent.is_default = 1
    # name 是 NOT NULL：仅非 null 时更新（防 DB 约束违反）
    if data.get("name") is not None:
        ent.name = data["name"]
    # nullable 字段（含 7 开票）：用 "x" in data 区分"未传"与"显式 null 清空"
    for f in ("entity_type", "theme_color", "invoice_title", "tax_id",
              "register_address", "register_phone", "bank_name",
              "bank_account_number", "invoice_email"):
        if f in data:
            setattr(ent, f, data[f])
    await db.commit()
    await db.refresh(ent)
    return ent


async def check_delete(db: AsyncSession, user_id: str, entity_id: str):
    """检查是否可删。返回驼峰 dict；不存在/不归属返回 None。"""
    ent = await _get_owned(db, user_id, entity_id)
    if not ent:
        return None
    locked = (await db.execute(
        select(func.count()).select_from(Ticket).where(
            Ticket.entity_id == entity_id,
            Ticket.status.in_(["exported", "reimbursed"]),
            Ticket.deleted_at.is_(None),
        )
    )).scalar() or 0
    ticket_count = (await db.execute(
        select(func.count()).select_from(Ticket).where(
            Ticket.entity_id == entity_id, Ticket.deleted_at.is_(None),
        )
    )).scalar() or 0
    trip_count = (await db.execute(
        select(func.count()).select_from(Trip).where(
            Trip.entity_id == entity_id, Trip.deleted_at.is_(None),
        )
    )).scalar() or 0
    total = (await db.execute(
        select(func.count()).select_from(ReimbursementEntity).where(
            ReimbursementEntity.user_id == user_id, ReimbursementEntity.deleted_at.is_(None),
        )
    )).scalar() or 0

    can_delete, reason = True, None
    if total <= 1:
        can_delete, reason = False, "至少保留一个报销主体"
    elif locked > 0:
        can_delete, reason = False, "存在已导出/已报销的票据，无法删除"
    return {"canDelete": can_delete, "reason": reason, "ticketCount": ticket_count, "tripCount": trip_count}


async def delete_entity(db: AsyncSession, user_id: str, entity_id: str):
    """删除主体（级联墓碑 + 派生黑名单）。返回 check dict；不通过则 route 层 409。"""
    check = await check_delete(db, user_id, entity_id)
    if check is None:
        return None
    if not check["canDelete"]:
        return check
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=365)
    # 1. entity 墓碑
    await db.execute(update(ReimbursementEntity).where(
        ReimbursementEntity.id == entity_id
    ).values(deleted_at=now, updated_at=now))
    # 2. trips 墓碑
    await db.execute(update(Trip).where(
        Trip.entity_id == entity_id, Trip.deleted_at.is_(None)
    ).values(deleted_at=now, updated_at=now))
    # 3. tickets 墓碑 + 发票号派生黑名单
    tickets = list((await db.execute(
        select(Ticket).where(Ticket.entity_id == entity_id, Ticket.deleted_at.is_(None))
    )).scalars().all())
    for t in tickets:
        t.deleted_at = now
        t.updated_at = now
        if t.invoice_number:
            db.add(DuplicateBlacklist(
                user_id=user_id, entity_id=entity_id,
                invoice_number=t.invoice_number, source_ticket_id=t.id, expires_at=expire,
            ))
    await db.commit()
    return check


async def _get_owned(db, user_id, entity_id):
    stmt = filter_visible(
        select(ReimbursementEntity).where(
            ReimbursementEntity.id == entity_id, ReimbursementEntity.user_id == user_id
        ),
        ReimbursementEntity,
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def _clear_other_defaults(db, user_id):
    await db.execute(update(ReimbursementEntity).where(
        ReimbursementEntity.user_id == user_id,
        ReimbursementEntity.is_default == 1,
        ReimbursementEntity.deleted_at.is_(None),
    ).values(is_default=0))


# ===== sync 协议（契约第 10 节）=====
async def list_all_by_user(db: AsyncSession, user_id: str):
    """sync bootstrap 用：拉用户全部可见主体（deleted_at IS NULL）。"""
    stmt = filter_visible(
        select(ReimbursementEntity).where(ReimbursementEntity.user_id == user_id),
        ReimbursementEntity,
    )
    return list((await db.execute(stmt)).scalars().all())


async def apply_pushed_change(db: AsyncSession, user_id: str, payload: dict):
    """sync push 用：upsert by (user_id, id)，无条件更新（push 即权威）。不 commit。"""
    eid = payload["id"]
    existing = (await db.execute(
        select(ReimbursementEntity).where(
            ReimbursementEntity.id == eid, ReimbursementEntity.user_id == user_id
        )
    )).scalar_one_or_none()
    if existing:
        existing.name = payload.get("name") or existing.name
        existing.entity_type = payload.get("entity_type") or existing.entity_type
        existing.theme_color = payload.get("theme_color") or existing.theme_color
        if payload.get("is_default") is not None:
            existing.is_default = 1 if payload["is_default"] else 0
        # 开票信息 7 字段（push 即权威，无条件覆盖含 nil，与 iOS applyRemoteChange 对称）
        existing.invoice_title = payload.get("invoice_title")
        existing.tax_id = payload.get("tax_id")
        existing.register_address = payload.get("register_address")
        existing.register_phone = payload.get("register_phone")
        existing.bank_name = payload.get("bank_name")
        existing.bank_account_number = payload.get("bank_account_number")
        existing.invoice_email = payload.get("invoice_email")
    else:
        existing = ReimbursementEntity(
            id=eid, user_id=user_id, name=payload.get("name", "未命名"),
            entity_type=payload.get("entity_type") or "personal",
            theme_color=payload.get("theme_color") or "#d4919a",
            is_default=1 if payload.get("is_default") else 0,
            invoice_title=payload.get("invoice_title"),
            tax_id=payload.get("tax_id"),
            register_address=payload.get("register_address"),
            register_phone=payload.get("register_phone"),
            bank_name=payload.get("bank_name"),
            bank_account_number=payload.get("bank_account_number"),
            invoice_email=payload.get("invoice_email"),
        )
        db.add(existing)
    await db.flush()
    return existing
