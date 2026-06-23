"""报销主体 DTO（驼峰对齐 iOS）。"""
from datetime import datetime
from pydantic import BaseModel, Field
from pydantic.alias_generators import to_camel


class _Camel(BaseModel):
    model_config = {"alias_generator": to_camel, "populate_by_name": True}


class EntityCreateRequest(_Camel):
    name: str = Field(..., max_length=100, description="主体名称")
    entity_type: str | None = Field(default="personal", description="personal/company")
    theme_color: str | None = Field(default=None, description="主题色")
    is_default: bool = Field(default=False, description="是否默认")


class EntityUpdateRequest(_Camel):
    name: str | None = None
    entity_type: str | None = None
    theme_color: str | None = None
    is_default: bool | None = None


class EntityDTO(_Camel):
    id: str
    user_id: str
    name: str
    entity_type: str | None = None
    theme_color: str | None = None
    is_default: bool
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, ent) -> "EntityDTO":
        return cls(
            id=str(ent.id), user_id=str(ent.user_id), name=ent.name,
            entity_type=ent.entity_type, theme_color=ent.theme_color,
            is_default=bool(ent.is_default),
            created_at=ent.created_at, updated_at=ent.updated_at,
        )


class EntityDeleteCheckResult(_Camel):
    can_delete: bool
    reason: str | None = None
    ticket_count: int = 0
    trip_count: int = 0
