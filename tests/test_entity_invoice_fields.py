"""扫码开票 v2：报销主体开票字段 schema/service 测试。

独立于 tests/test_entity.py（该文件有用户改动），用同套 conftest db/user fixture。
"""
from app.services import entity as es
from app.schemas.entity import EntityDTO


async def test_create_entity_with_invoice_fields(db, user):
    r = await es.create_entity(db, user, {
        "name": "公司A", "entity_type": "company", "theme_color": "#abc", "is_default": False,
        "invoice_title": "公司A有限公司", "tax_id": "91",
        "register_address": "北京市朝阳区", "register_phone": "010-12345678",
        "bank_name": "招商银行", "bank_account_number": "6225", "invoice_email": "f@a.com",
    })
    assert r.invoice_title == "公司A有限公司"
    assert r.tax_id == "91"
    assert r.register_address == "北京市朝阳区"
    assert r.register_phone == "010-12345678"
    assert r.bank_name == "招商银行"
    assert r.bank_account_number == "6225"
    assert r.invoice_email == "f@a.com"
    # EntityDTO.from_model 映射 7 字段（pull 链路）
    dto = EntityDTO.from_model(r)
    assert dto.invoice_title == "公司A有限公司"
    assert dto.bank_account_number == "6225"


async def test_update_entity_can_clear_invoice_field(db, user):
    """EntityUpdateRequest 允许显式 null 清空（service 用 'x' in data 区分未传 vs 清空）。"""
    r = await es.create_entity(db, user, {"name": "A", "tax_id": "91"})
    assert r.tax_id == "91"
    updated = await es.update_entity(db, user, str(r.id), {"tax_id": None})  # 显式清空
    assert updated.tax_id is None


async def test_update_entity_unset_field_not_clobbered(db, user):
    """未传的字段不被清空（'x' in data 语义：未传 = 保留原值）。"""
    r = await es.create_entity(db, user, {"name": "A", "tax_id": "91", "invoice_title": "T"})
    updated = await es.update_entity(db, user, str(r.id), {"name": "A2"})
    assert updated.name == "A2"
    assert updated.tax_id == "91"          # 未传 → 保留
    assert updated.invoice_title == "T"    # 未传 → 保留
