"""业务枚举常量与校验工具。
对齐 Docs/FOUNDATION.md §2.1 (TicketStatus) / §3.4 (ExpenseCategory) /
§4 (EntityType) / §5 (TripType)，以及 iOS Swift enum rawValue。

决策（0a/0b）：所有枚举 DB 层统一存字符串（与 iOS rawValue 一致），
不再做 int 映射，省去翻译层。本模块只提供合法值校验集 + 状态转换白名单。
未知值校验函数抛 ValueError，由 service 层转 HTTPException(422)。
"""

# === TicketStatus（FOUNDATION §2.1，7 态）===
VALID_TICKET_STATUSES = frozenset({
    "unreimbursed",    # 未报销
    "exported",        # 已导出
    "reimbursed",      # 已报销
    "voided",          # 已作废
    "pendingReceipt",  # 待补票
    "pendingConfirm",  # 待确认
    "noReceipt",       # 无票
})

# === ExpenseCategory（FOUNDATION §3.4，5 类）===
VALID_EXPENSE_CATEGORIES = frozenset({
    "transport",  # 交通
    "hotel",      # 住宿
    "dining",     # 餐饮
    "office",     # 办公
    "other",      # 其他
})

# === EntityType（FOUNDATION §4；对齐 iOS Enums.swift，2 类）===
VALID_ENTITY_TYPES = frozenset({
    "personal",  # 个人
    "company",   # 公司
})

# === TripType（FOUNDATION §5；对齐 iOS Enums.swift，1 类）===
VALID_TRIP_TYPES = frozenset({
    "business",  # 出差
})

# === 状态转换白名单（FOUNDATION §2.2）===
# key = from_status, value = 允许的 to_status 列表
# 注意 reimbursed/voided 不是终态：已报销可撤回、已作废可撤销（均回未报销）。
TICKET_STATUS_TRANSITIONS = {
    "unreimbursed": ["exported", "reimbursed", "voided"],       # 导出 / 直报 / 作废
    "exported": ["reimbursed", "unreimbursed", "voided"],       # 确认报销 / 撤回 / 作废
    "reimbursed": ["unreimbursed", "voided"],                   # 撤回 / 作废（非终态）
    "voided": ["unreimbursed"],                                 # 撤销作废（非终态）
    "pendingReceipt": ["unreimbursed", "noReceipt", "voided"],  # 上传发票 / 取消补票 / 作废
    "pendingConfirm": ["unreimbursed"],                         # 确认完成（不可作废）
    "noReceipt": ["unreimbursed", "pendingReceipt"],            # 补发票 / 标记待补票
}


def validate_ticket_status(value: str) -> str:
    """校验 TicketStatus 合法性。未知值抛 ValueError。"""
    if value not in VALID_TICKET_STATUSES:
        raise ValueError(f"未知 TicketStatus: {value}")
    return value


def validate_expense_category(value: str) -> str:
    """校验 ExpenseCategory 合法性。"""
    if value not in VALID_EXPENSE_CATEGORIES:
        raise ValueError(f"未知 ExpenseCategory: {value}")
    return value


def validate_entity_type(value: str | None) -> str | None:
    """校验 EntityType 合法性（允许 None）。"""
    if value is not None and value not in VALID_ENTITY_TYPES:
        raise ValueError(f"未知 EntityType: {value}")
    return value


def validate_trip_type(value: str) -> str:
    """校验 TripType 合法性。"""
    if value not in VALID_TRIP_TYPES:
        raise ValueError(f"未知 TripType: {value}")
    return value


def can_transition(from_status: str, to_status: str) -> bool:
    """检查 TicketStatus 状态转换是否合法（依据 FOUNDATION §2.2 白名单）。"""
    allowed = TICKET_STATUS_TRANSITIONS.get(from_status, [])
    return to_status in allowed
