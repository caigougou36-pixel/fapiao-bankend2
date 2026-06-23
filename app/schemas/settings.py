"""用户设置 DTO（驼峰）。JSON 字段 DTO 层 dict，DB 层 TEXT 存 JSON 字符串。"""
import json
from datetime import datetime
from pydantic import BaseModel
from pydantic.alias_generators import to_camel


class _Camel(BaseModel):
    model_config = {"alias_generator": to_camel, "populate_by_name": True}


class UserSettingsUpdateRequest(_Camel):
    reminder_global_enabled: bool | None = None
    reminder_type_toggles: dict | None = None
    reminder_rules: dict | None = None
    export_preferences: dict | None = None


class UserSettingsDTO(_Camel):
    reminder_global_enabled: bool
    reminder_type_toggles: dict | None = None
    reminder_rules: dict | None = None
    export_preferences: dict | None = None
    updated_at: datetime

    @classmethod
    def from_model(cls, s) -> "UserSettingsDTO":
        return cls(
            reminder_global_enabled=bool(s.reminder_global_enabled),
            reminder_type_toggles=json.loads(s.reminder_type_toggles) if s.reminder_type_toggles else None,
            reminder_rules=json.loads(s.reminder_rules) if s.reminder_rules else None,
            export_preferences=json.loads(s.export_preferences) if s.export_preferences else None,
            updated_at=s.updated_at,
        )
