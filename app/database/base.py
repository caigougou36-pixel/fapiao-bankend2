"""
数据库模型基类
提供通用字段：id、创建时间、更新时间、软删除标记
所有业务模型继承此基类
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类"""
    pass


class BaseModel(Base):
    """
    业务模型基类
    包含所有表通用的基础字段，业务模型继承此类即可
    """
    __abstract__ = True

    # 主键：UUID 格式，兼容多端同步场景
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        comment="主键ID"
    )
    # 创建时间
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=func.now(),
        comment="创建时间"
    )
    # 更新时间
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=func.now(),
        onupdate=func.now(),
        comment="更新时间"
    )
    # 软删除标记：0 正常，1 已删除
    is_deleted: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="软删除标记：0正常 1已删除"
    )

    def to_dict(self) -> dict:
        """模型转字典（基础序列化）"""
        result = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name, None)
            if isinstance(value, datetime):
                value = value.isoformat()
            result[column.name] = value
        return result
