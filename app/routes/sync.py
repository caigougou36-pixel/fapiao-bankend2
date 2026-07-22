"""sync 路由。三接口全部 JWT 鉴权 + user_id 隔离。"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.utils.security import get_current_user
from app.utils.response import success
from app.utils.query import require_user_id
from app.services import sync as sync_service
from app.schemas.sync import SyncPushRequest
from app.schemas.response import ResponseBase

router = APIRouter(prefix="/api/v1/sync", tags=["云同步"])


@router.get("/bootstrap", response_model=ResponseBase, summary="全量拉取")
async def bootstrap(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    return success(data=await sync_service.bootstrap(db, user_id))


@router.get("/changes", response_model=ResponseBase, summary="增量拉取（since 游标）")
async def changes(since: str | None = Query(None, description="ISO8601 游标（上次 serverTime）"),
                  current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    return success(data=await sync_service.changes(db, user_id, since))


@router.post("/push", response_model=ResponseBase, summary="推送本地变更")
async def push(req: SyncPushRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    result = await sync_service.push(db, user_id, req.model_dump(by_alias=False, exclude_unset=True))
    return success(data=result, msg="推送成功")
