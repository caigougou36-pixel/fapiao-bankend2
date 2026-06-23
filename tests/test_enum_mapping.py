"""enum_mapping 单测：校验集（合法+野值）+ 状态转换白名单（合法+非法路径）。
严格对齐 iOS Enums.swift rawValue + Docs/FOUNDATION.md §2.1/§2.2。"""
import pytest
from app.utils.enum_mapping import (
    VALID_TICKET_STATUSES,
    VALID_EXPENSE_CATEGORIES,
    VALID_ENTITY_TYPES,
    VALID_TRIP_TYPES,
    TICKET_STATUS_TRANSITIONS,
    validate_ticket_status,
    validate_expense_category,
    validate_entity_type,
    validate_trip_type,
    can_transition,
)


# === 校验集（对齐 iOS rawValue）===
def test_ticket_statuses_align_ios():
    # iOS 7 态
    assert VALID_TICKET_STATUSES == {
        "unreimbursed", "exported", "reimbursed", "voided",
        "pendingReceipt", "pendingConfirm", "noReceipt",
    }


def test_expense_categories_align_ios():
    # iOS 5 类
    assert VALID_EXPENSE_CATEGORIES == {"transport", "hotel", "dining", "office", "other"}


def test_entity_types_align_ios():
    # iOS 只有 personal/company（无 project）
    assert VALID_ENTITY_TYPES == {"personal", "company"}


def test_trip_types_align_ios():
    # iOS 只有 business
    assert VALID_TRIP_TYPES == {"business"}


# === 校验函数（合法值）===
def test_validate_ticket_status_ok():
    assert validate_ticket_status("unreimbursed") == "unreimbursed"
    assert validate_ticket_status("pendingReceipt") == "pendingReceipt"


def test_validate_ticket_status_wild():
    with pytest.raises(ValueError):
        validate_ticket_status("foo")
    with pytest.raises(ValueError):
        validate_ticket_status("")


def test_validate_expense_category_ok():
    assert validate_expense_category("transport") == "transport"


def test_validate_expense_category_wild():
    with pytest.raises(ValueError):
        validate_expense_category("education")


def test_validate_entity_type_none_ok():
    assert validate_entity_type(None) is None


def test_validate_entity_type_ok():
    assert validate_entity_type("personal") == "personal"
    assert validate_entity_type("company") == "company"


def test_validate_entity_type_wild():
    with pytest.raises(ValueError):
        validate_entity_type("project")  # iOS 无 project


def test_validate_trip_type_ok():
    assert validate_trip_type("business") == "business"


def test_validate_trip_type_wild():
    with pytest.raises(ValueError):
        validate_trip_type("training")  # iOS 无 training


# === 状态转换白名单（FOUNDATION §2.2，reimbursed/voided 非终态可撤回）===
def test_can_transition_legal_reimbursed_revoke():
    # 已报销可撤回（非终态）
    assert can_transition("reimbursed", "unreimbursed") is True


def test_can_transition_legal_voided_revoke():
    # 已作废可撤销（非终态）
    assert can_transition("voided", "unreimbursed") is True


def test_can_transition_illegal():
    assert can_transition("reimbursed", "exported") is False   # 已报销不能变已导出
    assert can_transition("pendingConfirm", "voided") is False  # 待确认不可作废
    assert can_transition("noReceipt", "voided") is False       # 无票不可作废


def test_transitions_align_foundation():
    # 完整对照 FOUNDATION §2.2 白名单
    assert set(TICKET_STATUS_TRANSITIONS["unreimbursed"]) == {"exported", "reimbursed", "voided"}
    assert set(TICKET_STATUS_TRANSITIONS["exported"]) == {"reimbursed", "unreimbursed", "voided"}
    assert set(TICKET_STATUS_TRANSITIONS["reimbursed"]) == {"unreimbursed", "voided"}
    assert set(TICKET_STATUS_TRANSITIONS["voided"]) == {"unreimbursed"}
    assert set(TICKET_STATUS_TRANSITIONS["pendingReceipt"]) == {"unreimbursed", "noReceipt", "voided"}
    assert set(TICKET_STATUS_TRANSITIONS["pendingConfirm"]) == {"unreimbursed"}
    assert set(TICKET_STATUS_TRANSITIONS["noReceipt"]) == {"unreimbursed", "pendingReceipt"}
