"""出差 DTO（驼峰）。tripStatus 为计算属性（不存储）。budget_items Text 存 JSON 字符串。"""
import json
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel
from pydantic.alias_generators import to_camel


class _Camel(BaseModel):
    model_config = {"alias_generator": to_camel, "populate_by_name": True}


def calc_trip_status(trip) -> str:
    """计算 tripStatus：upcoming / ongoing / completed（根据 start/end 与当前比较）。"""
    if not trip.start_date or not trip.end_date:
        return "upcoming"
    now = datetime.now(timezone.utc)
    start, end = trip.start_date, trip.end_date
    if start.tzinfo is None:  # SQLite 存 naive
        now = now.replace(tzinfo=None)
    if now < start:
        return "upcoming"
    if now > end:
        return "completed"
    return "ongoing"


class TripCreateRequest(_Camel):
    entity_id: str
    title: str
    destination: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    company: str | None = None
    has_budget: bool = False
    budget_items: list | None = None
    notes: str | None = None
    calendar_event_id: str | None = None
    reminder_id: str | None = None


class TripUpdateRequest(_Camel):
    title: str | None = None
    destination: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    company: str | None = None
    has_budget: bool | None = None
    budget_items: list | None = None
    notes: str | None = None
    calendar_event_id: str | None = None
    reminder_id: str | None = None


class TripDeleteRequest(_Camel):
    ticket_ids_to_delete: list[str] | None = None


class TripDTO(_Camel):
    id: str
    user_id: str
    entity_id: str | None = None
    trip_type: str = "business"
    title: str
    destination: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    company: str | None = None
    has_budget: bool = False
    budget_items: list | None = None
    notes: str | None = None
    calendar_event_id: str | None = None
    reminder_id: str | None = None
    trip_status: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_model(cls, trip) -> "TripDTO":
        return cls(
            id=str(trip.id), user_id=str(trip.user_id),
            entity_id=str(trip.entity_id) if trip.entity_id else None,
            trip_type=trip.trip_type, title=trip.title, destination=trip.destination,
            start_date=trip.start_date, end_date=trip.end_date, company=trip.company,
            has_budget=bool(trip.has_budget),
            budget_items=json.loads(trip.budget_items) if trip.budget_items else None,
            notes=trip.notes, calendar_event_id=trip.calendar_event_id, reminder_id=trip.reminder_id,
            trip_status=calc_trip_status(trip),
            created_at=trip.created_at, updated_at=trip.updated_at,
        )


class TripDeleteResult(_Camel):
    retained_count: int = 0
    deleted_count: int = 0
