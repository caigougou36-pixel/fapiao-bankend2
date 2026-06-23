"""用户设置路由。JWT 鉴权。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.utils.security import get_current_user
from app.utils.response import success
from app.utils.query import require_user_id
from app.services import settings as settings_service
from app.schemas.settings import UserSettingsDTO, UserSettingsUpdateRequest
from app.schemas.response import ResponseBase

router = APIRouter(prefix="/api/v1/settings", tags=["用户设置"])


@router.get("", response_model=ResponseBase, summary="获取用户设置（无则建默认）")
async def get_settings(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    s = await settings_service.get_settings(db, user_id)
    return success(data=UserSettingsDTO.from_model(s).model_dump(by_alias=True))


@router.put("", response_model=ResponseBase, summary="更新用户设置（覆盖）")
async def update_settings(req: UserSettingsUpdateRequest, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    s = await settings_service.update_settings(db, user_id, req.model_dump(exclude_unset=True, by_alias=False))
    return success(data=UserSettingsDTO.from_model(s).model_dump(by_alias=True), msg="更新成功")
