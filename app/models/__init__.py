"""
模型聚合包
导入所有模型以便 Base.metadata 注册
"""
from app.models.user import User
from app.models.user_settings import UserSettings
from app.models.ticket import (
    Ticket,
    ReimbursementEntity,
    Trip,
    DuplicateBlacklist,
)
from app.models.sms_code import SmsCode

__all__ = [
    "User",
    "UserSettings",
    "Ticket",
    "ReimbursementEntity",
    "Trip",
    "DuplicateBlacklist",
    "SmsCode",
]
