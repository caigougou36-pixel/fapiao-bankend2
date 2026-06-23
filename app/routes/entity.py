"""报销主体路由。全部 JWT 鉴权 + user_id 隔离 + deleted_at 可见性。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.utils.security import get_current_user
from app.utils.response import success
from app.utils.query import require_user_id
from app.services import entity as entity_service
from app.schemas.entity import EntityCreateRequest, EntityUpdateRequest, EntityDTO
from app.schemas.response import ResponseBase

router = APIRouter(prefix="/api/v1/entities", tags=["报销主体"])


@router.get("", response_model=ResponseBase, summary="列出报销主体")
async def list_entities(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    rows = await entity_service.list_entities(db, user_id)
    return success(data=[EntityDTO.from_model(r).model_dump(by_alias=True) for r in rows])


@router.post("", response_model=ResponseBase, summary="创建报销主体")
async def create_entity(req: EntityCreateRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    ent = await entity_service.create_entity(db, user_id, req.model_dump(by_alias=False))
    return success(data=EntityDTO.from_model(ent).model_dump(by_alias=True), msg="创建成功")


@router.put("/{entity_id}", response_model=ResponseBase, summary="更新报销主体")
async def update_entity(entity_id: str, req: EntityUpdateRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    data = req.model_dump(exclude_unset=True, by_alias=False)
    ent = await entity_service.update_entity(db, user_id, entity_id, data)
    if not ent:
        raise HTTPException(status_code=404, detail="主体不存在")
    return success(data=EntityDTO.from_model(ent).model_dump(by_alias=True))


@router.get("/{entity_id}/check-delete", response_model=ResponseBase, summary="检查主体是否可删")
async def check_delete(entity_id: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    result = await entity_service.check_delete(db, user_id, entity_id)
    if result is None:
        raise HTTPException(status_code=404, detail="主体不存在")
    return success(data=result)


@router.delete("/{entity_id}", response_model=ResponseBase, summary="删除报销主体（软删除+级联）")
async def delete_entity(entity_id: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    result = await entity_service.delete_entity(db, user_id, entity_id)
    if result is None:
        raise HTTPException(status_code=404, detail="主体不存在")
    if not result["canDelete"]:
        raise HTTPException(status_code=409, detail=result["reason"])
    return success(msg="删除成功")
