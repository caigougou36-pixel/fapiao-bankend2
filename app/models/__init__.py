"""
模型聚合包：导入所有模型以便 Base.metadata 注册全部表。
向后兼容：旧的 `from app.models.ticket import ReimbursementEntity/Trip/DuplicateBlacklist` 仍可用（见末尾 shim）。
"""
from app.models.user import User
from app.models.user_settings import UserSettings
from app.models.sms_code import SmsCode
from app.models.uploaded_file import UploadedFile
from app.models.ticket import Ticket
from app.models.reimbursement_entity import ReimbursementEntity
from app.models.trip import Trip
from app.models.duplicate_blacklist import DuplicateBlacklist

# 向后兼容：旧的「从 ticket 模块导入另外 3 个业务类」写法仍可用
import app.models.ticket as _ticket
_ticket.ReimbursementEntity = ReimbursementEntity
_ticket.Trip = Trip
_ticket.DuplicateBlacklist = DuplicateBlacklist

__all__ = [
    "User",
    "UserSettings",
    "SmsCode",
    "UploadedFile",
    "Ticket",
    "ReimbursementEntity",
    "Trip",
    "DuplicateBlacklist",
]
