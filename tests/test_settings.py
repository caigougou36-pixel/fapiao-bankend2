"""settings 模块测试：GET 自动建默认 + PUT 覆盖 + JSON 字段序列化。"""
import json
from app.services import settings as ss


async def test_get_auto_create_default(db, user):
    s = await ss.get_settings(db, user)
    assert s.reminder_global_enabled == 1


async def test_update_settings(db, user):
    s = await ss.update_settings(db, user, {"reminder_global_enabled": False, "reminder_type_toggles": {"p0": True}})
    assert s.reminder_global_enabled == 0
    assert json.loads(s.reminder_type_toggles) == {"p0": True}


async def test_route_get(client):
    r = await client.get("/api/v1/settings")
    assert r.status_code == 200 and r.json()["data"]["reminderGlobalEnabled"] is True


async def test_route_update(client):
    r = await client.put("/api/v1/settings", json={"reminderGlobalEnabled": False})
    assert r.status_code == 200 and r.json()["data"]["reminderGlobalEnabled"] is False
