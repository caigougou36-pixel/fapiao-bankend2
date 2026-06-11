"""
数据库会话管理
提供异步引擎、会话工厂、数据库初始化
支持同步引擎供 SQLAdmin 使用
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config.settings import settings
import logging

logger = logging.getLogger(__name__)

# ==================== 异步引擎（FastAPI 主应用使用） ====================
async_engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_recycle=settings.DB_POOL_RECYCLE,
    echo=settings.DEBUG,
    pool_pre_ping=True,
)

# 异步会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# ==================== 同步引擎（SQLAdmin 后台面板使用） ====================
sync_engine = create_engine(
    settings.DATABASE_URL_SYNC,
    pool_size=5,
    max_overflow=10,
    echo=settings.DEBUG,
    pool_pre_ping=True,
)

SyncSessionLocal = sessionmaker(bind=sync_engine, autocommit=False, autoflush=False)


async def get_db() -> AsyncSession:
    """
    获取异步数据库会话（依赖注入用）
    - 不在依赖层自动 commit（写操作由 service 显式 commit）
    - 异常时回滚
    - 确保会话正确关闭
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """应用启动时初始化数据库（创建所有表）"""
    from app.database.base import Base
    # 导入所有模型，确保 Base.metadata 包含所有表定义
    # reimbursement_entity/trip/duplicate_blacklist 目前仍在 ticket.py 中
    from app.models import (  # noqa: F401
        user,
        user_settings,
        ticket,
        sms_code,
    )

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("数据库初始化完成")
