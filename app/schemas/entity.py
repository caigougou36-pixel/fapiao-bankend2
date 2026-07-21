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
    # 开票信息（扫码开票 v2，7 字段，全可选）
    invoice_title: str | None = Field(default=None, max_length=100)
    tax_id: str | None = Field(default=None, max_length=50)
    register_address: str | None = Field(default=None, max_length=255)
    register_phone: str | None = Field(default=None, max_length=50)
    bank_name: str | None = Field(default=None, max_length=100)
    bank_account_number: str | None = Field(default=None, max_length=50)
    invoice_email: str | None = Field(default=None, max_length=100)


class EntityUpdateRequest(_Camel):
    name: str | None = None
    entity_type: str | None = None
    theme_color: str | None = None
    is_default: bool | None = None
    # 开票信息：允许显式 null 清空（service 用 "x" in data 区分未传 vs 清空）
    invoice_title: str | None = None
    tax_id: str | None = None
    register_address: str | None = None
    register_phone: str | None = None
    bank_name: str | None = None
    bank_account_number: str | None = None
    invoice_email: str | None = None


class EntityDTO(_Camel):
    id: str
    user_id: str
    name: str
    entity_type: str | None = None
    theme_color: str | None = None
    is_default: bool
    created_at: datetime
    updated_at: datetime
    # 开票信息（7 字段，老数据/未填为 None）
    invoice_title: str | None = None
    tax_id: str | None = None
    register_address: str | None = None
    register_phone: str | None = None
    bank_name: str | None = None
    bank_account_number: str | None = None
    invoice_email: str | None = None

    @classmethod
    def from_model(cls, ent) -> "EntityDTO":
        return cls(
            id=str(ent.id), user_id=str(ent.user_id), name=ent.name,
            entity_type=ent.entity_type, theme_color=ent.theme_color,
            is_default=bool(ent.is_default),
            created_at=ent.created_at, updated_at=ent.updated_at,
            invoice_title=ent.invoice_title, tax_id=ent.tax_id,
            register_address=ent.register_address, register_phone=ent.register_phone,
            bank_name=ent.bank_name, bank_account_number=ent.bank_account_number,
            invoice_email=ent.invoice_email,
        )


class EntityDeleteCheckResult(_Camel):
    can_delete: bool
    reason: str | None = None
    ticket_count: int = 0
    trip_count: int = 0
