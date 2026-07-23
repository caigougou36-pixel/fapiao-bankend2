"""票据 DTO（驼峰对齐 iOS，amount 字符串传输）。"""
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator
from pydantic.alias_generators import to_camel


class _Camel(BaseModel):
    model_config = {"alias_generator": to_camel, "populate_by_name": True}


class TicketCreateRequest(_Camel):
    entity_id: str
    amount: str = Field(..., description="金额字符串")
    expense_date: datetime
    invoice_number: str | None = None
    merchant_name: str | None = None
    category: str | None = "other"
    status: str | None = "unreimbursed"
    images: list | None = None
    notes: str | None = None
    source_record_id: str | None = None
    original_amount: str | None = None
    trip_id: str | None = None
    duplicate_confirmed: bool = False

    @field_validator("amount")
    @classmethod
    def _amount_positive(cls, v):
        if Decimal(v) <= 0:
            raise ValueError("金额必须大于 0")
        return v


class TicketUpdateRequest(_Camel):
    amount: str | None = None
    expense_date: datetime | None = None
    invoice_number: str | None = None
    merchant_name: str | None = None
    category: str | None = None
    images: list | None = None
    notes: str | None = None
    source_record_id: str | None = None
    original_amount: str | None = None
    trip_id: str | None = None
    invoice_url: str | None = None


class TicketStatusChangeRequest(_Camel):
    status: str


class BatchStatusChangeRequest(_Camel):
    ticket_ids: list[str]
    status: str


class DuplicateCheckRequest(_Camel):
    entity_id: str  # 不进查重 WHERE，仅业务上下文
    invoice_number: str | None = None
    amount: str | None = None
    expense_date: datetime | None = None
    category: str | None = None


class LinkTripRequest(_Camel):
    trip_id: str | None = None  # NULL = 取消关联


class TicketDTO(_Camel):
    id: str
    user_id: str
    entity_id: str | None = None
    trip_id: str | None = None
    invoice_number: str | None = None
    amount: str
    original_amount: str | None = None
    expense_date: datetime | None = None
    merchant_name: str | None = None
    category: str | None = None
    status: str
    images: list | None = None
    notes: str | None = None
    source_record_id: str | None = None
    is_anomalous: bool = False
    status_changed_at: datetime | None = None
    exported_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    invoice_url: str | None = None

    @classmethod
    def from_model(cls, t) -> "TicketDTO":
        return cls(
            id=str(t.id), user_id=str(t.user_id),
            entity_id=str(t.entity_id) if t.entity_id else None,
            trip_id=str(t.trip_id) if t.trip_id else None,
            invoice_number=t.invoice_number, amount=str(t.amount),
            original_amount=str(t.original_amount) if t.original_amount else None,
            expense_date=t.expense_date, merchant_name=t.merchant_name, category=t.category,
            status=t.status, images=t.images, notes=t.notes, source_record_id=t.source_record_id,
            is_anomalous=bool(t.is_anomalous), status_changed_at=t.status_changed_at,
            exported_at=t.exported_at, created_at=t.created_at, updated_at=t.updated_at,
            invoice_url=t.invoice_url,
        )
