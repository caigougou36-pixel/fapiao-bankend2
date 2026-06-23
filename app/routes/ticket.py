"""票据路由。JWT 鉴权 + user_id 隔离 + 查重 + 状态机。"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.utils.security import get_current_user
from app.utils.response import success
from app.utils.query import require_user_id
from app.services import ticket as ts
from app.schemas.ticket import (
    TicketCreateRequest, TicketUpdateRequest, TicketStatusChangeRequest,
    BatchStatusChangeRequest, DuplicateCheckRequest, LinkTripRequest, TicketDTO,
)
from app.schemas.response import ResponseBase

router = APIRouter(prefix="/api/v1/tickets", tags=["票据管理"])


@router.get("", response_model=ResponseBase, summary="票据列表（分页+筛选）")
async def list_tickets(
    entityId: str | None = None, status: str | None = None, category: str | None = None,
    tripId: str | None = None, keyword: str | None = None,
    page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user_id = require_user_id(current_user)
    statuses = [s for s in status.split(",")] if status else None
    items, total, p, ps, tp = await ts.list_tickets(db, user_id, {
        "entity_id": entityId, "status": statuses, "category": category,
        "trip_id": tripId, "keyword": keyword, "page": page, "page_size": pageSize,
    })
    data = {
        "items": [TicketDTO.from_model(i).model_dump(by_alias=True) for i in items],
        "total": total, "page": p, "pageSize": ps, "totalPages": tp,
    }
    return success(data=data)


@router.post("", response_model=ResponseBase, summary="创建票据（含查重）")
async def create_ticket(req: TicketCreateRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    try:
        t = await ts.create_ticket(db, user_id, req.model_dump(by_alias=False))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return success(data=TicketDTO.from_model(t).model_dump(by_alias=True), msg="创建成功")


@router.post("/duplicate-check", response_model=ResponseBase, summary="查重预检（不创建）")
async def duplicate_check(req: DuplicateCheckRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    result = await ts.duplicate_check(db, user_id, req.model_dump(by_alias=False))
    return success(data=result)


@router.patch("/batch-status", response_model=ResponseBase, summary="批量改状态（原子）")
async def batch_status(req: BatchStatusChangeRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    try:
        result = await ts.batch_status(db, user_id, req.ticket_ids, req.status)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return success(data=result)


@router.get("/{ticket_id}", response_model=ResponseBase, summary="票据详情")
async def get_ticket(ticket_id: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    t = await ts.get_ticket(db, user_id, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="票据不存在")
    return success(data=TicketDTO.from_model(t).model_dump(by_alias=True))


@router.put("/{ticket_id}", response_model=ResponseBase, summary="更新票据")
async def update_ticket(ticket_id: str, req: TicketUpdateRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    try:
        t = await ts.update_ticket(db, user_id, ticket_id, req.model_dump(exclude_unset=True, by_alias=False))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if not t:
        raise HTTPException(status_code=404, detail="票据不存在")
    return success(data=TicketDTO.from_model(t).model_dump(by_alias=True))


@router.delete("/{ticket_id}", response_model=ResponseBase, summary="删除票据（软删+黑名单）")
async def delete_ticket(ticket_id: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    ok = await ts.delete_ticket(db, user_id, ticket_id)
    if not ok:
        raise HTTPException(status_code=404, detail="票据不存在")
    return success(msg="删除成功")


@router.patch("/{ticket_id}/status", response_model=ResponseBase, summary="改票据状态（状态机守护）")
async def change_status(ticket_id: str, req: TicketStatusChangeRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    try:
        t = await ts.change_status(db, user_id, ticket_id, req.status)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if not t:
        raise HTTPException(status_code=404, detail="票据不存在")
    return success(data=TicketDTO.from_model(t).model_dump(by_alias=True))


@router.patch("/{ticket_id}/link-trip", response_model=ResponseBase, summary="关联/取消出差")
async def link_trip(ticket_id: str, req: LinkTripRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    try:
        t = await ts.link_trip(db, user_id, ticket_id, req.trip_id)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if not t:
        raise HTTPException(status_code=404, detail="票据不存在")
    return success(data=TicketDTO.from_model(t).model_dump(by_alias=True))
