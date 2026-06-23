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


# ===== sync 协议（契约第 10 节）=====
async def list_all_by_user(db: AsyncSession, user_id: str) -> UserSettings:
    """sync bootstrap 用：返回用户设置（无则建默认）。"""
    return await get_settings(db, user_id)


async def apply_pushed_change(db: AsyncSession, user_id: str, payload: dict) -> UserSettings:
    """sync push 用：整文档 LWW 覆盖（payload.updated_at 新者胜）。
    不调 get_settings（其内部 commit 会破坏 push 事务），直接查 + flush。
    """
    s = (await db.execute(select(UserSettings).where(
        UserSettings.user_id == user_id, UserSettings.is_deleted == 0
    ))).scalar_one_or_none()
    if not s:
        s = UserSettings(user_id=user_id, reminder_global_enabled=1)
        db.add(s)
    else:
        payload_updated = payload.get("updated_at")
        if payload_updated and s.updated_at and payload_updated <= s.updated_at:
            return s  # DB 更新，跳过（LWW）
    if payload.get("reminder_global_enabled") is not None:
        s.reminder_global_enabled = 1 if payload["reminder_global_enabled"] else 0
    if payload.get("reminder_type_toggles") is not None:
        s.reminder_type_toggles = json.dumps(payload["reminder_type_toggles"])
    if payload.get("reminder_rules") is not None:
        s.reminder_rules = json.dumps(payload["reminder_rules"])
    if payload.get("export_preferences") is not None:
        s.export_preferences = json.dumps(payload["export_preferences"])
    await db.flush()
    return s
