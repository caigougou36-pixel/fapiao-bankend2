"""pytest 共享 fixture：内存 SQLite + AsyncSession。"""
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from app.database.base import Base
import app.models  # 触发所有 model 注册到 Base.metadata


@pytest_asyncio.fixture
async def engine():
    """每测一个全新内存 SQLite 引擎，建全部表。"""
    eng = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine):
    """每测独立 session（expire_on_commit=False 方便读对象属性）。"""
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
