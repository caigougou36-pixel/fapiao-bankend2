"""上传文件记录模型（非同步表，用 is_deleted）。file 模块用。
通过 tickets.images JSON 引用，无外键约束；删除 Ticket 不级联删文件。"""
from sqlalchemy import String, Integer, BigInteger
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import UserBaseModel


class UploadedFile(UserBaseModel):
    """上传文件表"""
    __tablename__ = "uploaded_files"
    __table_args__ = (
        {"comment": "上传文件表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="上传用户ID")
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="原始文件名")
    file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="文件大小（字节）")
    content_type: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="MIME类型")
    storage_type: Mapped[str] = mapped_column(String(20), nullable=False, default="local", comment="存储类型：local/oss")
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False, comment="存储路径（local:文件系统 / oss:object key）")
    access_url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="访问URL（OSS须签名URL）")
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True, comment="文件SHA256（去重预留）")
