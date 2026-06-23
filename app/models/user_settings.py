"""
用户配置模型（单行结构化，对齐 iOS SwiftData UserSettings + 数据库设计.md）。
每用户单条（uk_user_id），存储提醒总开关 + 各类开关 + 阈值规则 + 导出偏好。
不走墓碑删除（只 update），继承 UserBaseModel 保留 is_deleted（用户表范畴，不参与业务墓碑同步）。

阶段 1 改造：从 key-value（setting_key/setting_value）改为单行结构化。
"""
from sqlalchemy import String, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import UserBaseModel


class UserSettings(UserBaseModel):
    """用户配置表（每用户单行）"""
    __tablename__ = "user_settings"
    __table_args__ = (
        UniqueConstraint("user_id", name="uk_user_id"),
        {"comment": "用户配置表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    reminder_global_enabled: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, comment="提醒总开关：0关 1开（仅控制显示，检测始终运行）"
    )
    reminder_type_toggles: Mapped[str | None] = mapped_column(Text, nullable=True, comment="各提醒类型开关 JSON")
    reminder_rules: Mapped[str | None] = mapped_column(Text, nullable=True, comment="提醒阈值规则 JSON")
    export_preferences: Mapped[str | None] = mapped_column(Text, nullable=True, comment="导出偏好 JSON")
