"""sync 模块 DTO（驼峰，严格对齐 Docs/数据库设计.md「Sync 模块 4 个 DTO」）。
复用批次 A 的 EntityDTO/TicketDTO/TripDTO/UserSettingsDTO。"""
from datetime import datetime
from pydantic import BaseModel, Field
from pydantic.alias_generators import to_camel
from app.schemas.entity import EntityDTO
from app.schemas.ticket import TicketDTO
from app.schemas.trip import TripDTO
from app.schemas.settings import UserSettingsDTO


class _Camel(BaseModel):
    model_config = {"alias_generator": to_camel, "populate_by_name": True}


class Tombstone(_Camel):
    """墓碑：type ∈ {ticket, trip, entity}（无 blacklist，黑名单后端派生）。"""
    type: str
    id: str
    deleted_at: datetime


class BlacklistDTO(_Camel):
    id: str
    invoice_number: str
    entity_id: str | None = None
    expires_at: datetime | None = None
    created_at: datetime

    @classmethod
    def from_model(cls, b) -> "BlacklistDTO":
        return cls(
            id=str(b.id), invoice_number=b.invoice_number,
            entity_id=str(b.entity_id) if b.entity_id else None,
            expires_at=b.expires_at, created_at=b.created_at,
        )


class SyncPushRequest(_Camel):
    device_id: str = Field(..., description="设备标识")
    entities: list[EntityDTO] = Field(default_factory=list)
    tickets: list[TicketDTO] = Field(default_factory=list)
    trips: list[TripDTO] = Field(default_factory=list)
    settings: UserSettingsDTO | None = None
    deleted: list[Tombstone] = Field(default_factory=list)


class SyncPullResponse(_Camel):
    """bootstrap / changes 共用响应。"""
    entities: list[EntityDTO] = Field(default_factory=list)
    tickets: list[TicketDTO] = Field(default_factory=list)
    trips: list[TripDTO] = Field(default_factory=list)
    blacklist: list[BlacklistDTO] = Field(default_factory=list)
    settings: UserSettingsDTO | None = None
    deleted: list[Tombstone] = Field(default_factory=list)
    server_time: datetime
    has_more: bool = False


class SyncPushResponse(_Camel):
    server_time: datetime
    applied: dict
    conflicts: list = Field(default_factory=list)  # 第一版 LWW 自动解决，预留
