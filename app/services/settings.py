"""用户设置服务。GET 自动建默认（reminder_global_enabled=1）；PUT 覆盖。每用户单行。"""
import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user_settings import UserSettings


async def get_settings(db: AsyncSession, user_id: str) -> UserSettings:
    s = (await db.execute(select(UserSettings).where(
        UserSettings.user_id == user_id, UserSettings.is_deleted == 0
    ))).scalar_one_or_none()
    if not s:
        s = UserSettings(user_id=user_id, reminder_global_enabled=1)
        db.add(s)
        await db.commit()
        await db.refresh(s)
    return s


async def update_settings(db: AsyncSession, user_id: str, data: dict) -> UserSettings:
    s = await get_settings(db, user_id)  # 自动建默认
    if data.get("reminder_global_enabled") is not None:
        s.reminder_global_enabled = 1 if data["reminder_global_enabled"] else 0
    if data.get("reminder_type_toggles") is not None:
        s.reminder_type_toggles = json.dumps(data["reminder_type_toggles"])
    if data.get("reminder_rules") is not None:
        s.reminder_rules = json.dumps(data["reminder_rules"])
    if data.get("export_preferences") is not None:
        s.export_preferences = json.dumps(data["export_preferences"])
    await db.commit()
    await db.refresh(s)
    return s
