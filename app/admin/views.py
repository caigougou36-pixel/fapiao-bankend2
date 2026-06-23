"""
SQLAdmin 后台管理视图
提供可视化的数据库管理面板
"""
from sqladmin import ModelView
from app.models.user import User
from app.models.user_settings import UserSettings
from app.models.uploaded_file import UploadedFile
from app.models.ticket import Ticket, ReimbursementEntity, Trip, DuplicateBlacklist


class UserAdmin(ModelView, model=User):
    """用户管理视图"""
    column_list = [User.id, User.phone, User.nickname, User.status, User.created_at]
    column_searchable_list = [User.phone, User.nickname]
    column_sortable_list = [User.created_at, User.last_login_at]
    column_default_sort = [(User.created_at, True)]
    name = "用户"
    name_plural = "用户管理"
    icon = "fa-solid fa-user"
    can_delete = False


class UserSettingsAdmin(ModelView, model=UserSettings):
    """用户配置管理视图"""
    column_list = [UserSettings.id, UserSettings.user_id, UserSettings.reminder_global_enabled, UserSettings.updated_at]
    name = "用户配置"
    name_plural = "用户配置管理"
    icon = "fa-solid fa-gear"


class TicketAdmin(ModelView, model=Ticket):
    """票据管理视图"""
    column_list = [Ticket.id, Ticket.user_id, Ticket.invoice_number, Ticket.amount, Ticket.status, Ticket.expense_date, Ticket.images, Ticket.deleted_at]
    column_searchable_list = [Ticket.invoice_number, Ticket.merchant_name]
    column_sortable_list = [Ticket.expense_date, Ticket.amount, Ticket.created_at]
    column_default_sort = [(Ticket.created_at, True)]
    name = "票据"
    name_plural = "票据管理"
    icon = "fa-solid fa-receipt"


class ReimbursementEntityAdmin(ModelView, model=ReimbursementEntity):
    """报销主体管理视图"""
    column_list = [ReimbursementEntity.id, ReimbursementEntity.user_id, ReimbursementEntity.name, ReimbursementEntity.is_default, ReimbursementEntity.deleted_at]
    name = "报销主体"
    name_plural = "报销主体管理"
    icon = "fa-solid fa-building"


class TripAdmin(ModelView, model=Trip):
    """出差行程管理视图"""
    column_list = [Trip.id, Trip.user_id, Trip.title, Trip.destination, Trip.start_date, Trip.end_date, Trip.trip_type, Trip.deleted_at]
    column_searchable_list = [Trip.title, Trip.destination]
    name = "出差行程"
    name_plural = "出差行程管理"
    icon = "fa-solid fa-plane"


class DuplicateBlacklistAdmin(ModelView, model=DuplicateBlacklist):
    """查重黑名单管理视图"""
    column_list = [DuplicateBlacklist.id, DuplicateBlacklist.user_id, DuplicateBlacklist.entity_id, DuplicateBlacklist.invoice_number, DuplicateBlacklist.expires_at, DuplicateBlacklist.deleted_at]
    column_searchable_list = [DuplicateBlacklist.invoice_number]
    name = "查重黑名单"
    name_plural = "查重黑名单管理"
    icon = "fa-solid fa-ban"


class UploadedFileAdmin(ModelView, model=UploadedFile):
    """上传文件管理视图"""
    column_list = [UploadedFile.id, UploadedFile.user_id, UploadedFile.file_name, UploadedFile.file_size, UploadedFile.content_type, UploadedFile.created_at]
    column_searchable_list = [UploadedFile.file_name]
    column_sortable_list = [UploadedFile.created_at, UploadedFile.file_size]
    column_default_sort = [(UploadedFile.created_at, True)]
    name = "上传文件"
    name_plural = "上传文件管理"
    icon = "fa-solid fa-file"
