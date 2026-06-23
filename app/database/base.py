"""数据库模型基类。三层：
- BaseModel: id + created_at + updated_at（不带任何删除字段）
- SoftDeleteModel(BaseModel): + deleted_at（业务表，sync 墓碑时间戳）
- UserBaseModel(BaseModel): + is_deleted（用户/auth 表，长期保留，不破坏现有 auth 逻辑）
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类。"""
    pass


class BaseModel(Base):
    """所有表根基类：只有 id + created_at + updated_at。"""
    __abstract__ = True

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4()), comment="主键ID"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=func.now(), onupdate=func.now(), comment="更新时间"
    )


class SoftDeleteModel(BaseModel):
    """业务表基类：加 deleted_at（软删除墓碑时间戳，sync 用）。"""
    __abstract__ = True
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, index=True, comment="软删除时间戳"
    )


class UserBaseModel(BaseModel):
    """用户/auth 表基类：保留 is_deleted（auth 模块长期依赖，非临时货）。"""
    __abstract__ = True
    is_deleted: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, index=True, comment="软删除标记：0正常 1已删除"
    )

    def to_dict(self) -> dict:
        """模型转字典（auth 序列化兼容）。"""
        result = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name, None)
            if isinstance(value, datetime):
                value = value.isoformat()
            result[column.name] = value
        return result
