"""出差路由。JWT 鉴权 + user_id 隔离。"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.utils.security import get_current_user
from app.utils.response import success
from app.utils.query import require_user_id
from app.services import trip as trip_service
from app.schemas.trip import TripCreateRequest, TripUpdateRequest, TripDeleteRequest, TripDTO
from app.schemas.ticket import TicketDTO
from app.schemas.response import ResponseBase

router = APIRouter(prefix="/api/v1/trips", tags=["出差管理"])


@router.get("", response_model=ResponseBase, summary="出差列表（分页）")
async def list_trips(
    entityId: str | None = None, startDate: str | None = None, endDate: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1), pageSize: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    user_id = require_user_id(current_user)
    items, total, p, ps, tp = await trip_service.list_trips(db, user_id, {
        "entity_id": entityId, "start_date": startDate, "end_date": endDate,
        "page": page, "page_size": pageSize,
    })
    dtos = [TripDTO.from_model(i) for i in items]
    if status:  # tripStatus 是计算属性，Python 层过滤
        dtos = [d for d in dtos if d.trip_status == status]
    data = {
        "items": [d.model_dump(by_alias=True) for d in dtos],
        "total": total, "page": p, "pageSize": ps, "totalPages": tp,
    }
    return success(data=data)


@router.post("", response_model=ResponseBase, summary="创建出差")
async def create_trip(req: TripCreateRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    trip = await trip_service.create_trip(db, user_id, req.model_dump(by_alias=False))
    return success(data=TripDTO.from_model(trip).model_dump(by_alias=True), msg="创建成功")


@router.get("/{trip_id}/tickets", response_model=ResponseBase, summary="出差的票据列表")
async def get_trip_tickets(trip_id: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    rows = await trip_service.get_trip_tickets(db, user_id, trip_id)
    return success(data=[TicketDTO.from_model(t).model_dump(by_alias=True) for t in rows])


@router.get("/{trip_id}", response_model=ResponseBase, summary="出差详情")
async def get_trip(trip_id: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    trip = await trip_service.get_trip(db, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=404, detail="出差不存在")
    return success(data=TripDTO.from_model(trip).model_dump(by_alias=True))


@router.put("/{trip_id}", response_model=ResponseBase, summary="更新出差")
async def update_trip(trip_id: str, req: TripUpdateRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    trip = await trip_service.update_trip(db, user_id, trip_id, req.model_dump(exclude_unset=True, by_alias=False))
    if not trip:
        raise HTTPException(status_code=404, detail="出差不存在")
    return success(data=TripDTO.from_model(trip).model_dump(by_alias=True))


@router.delete("/{trip_id}", response_model=ResponseBase, summary="删除出差（票据保护+选择性删除）")
async def delete_trip(trip_id: str, req: TripDeleteRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    try:
        result = await trip_service.delete_trip(db, user_id, trip_id, req.ticket_ids_to_delete)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    if result is None:
        raise HTTPException(status_code=404, detail="出差不存在")
    return success(data=result, msg="删除成功")
