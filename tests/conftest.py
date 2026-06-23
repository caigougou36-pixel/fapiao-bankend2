"""pytest 共享 fixture：内存 SQLite + AsyncSession + 测试用户 + 鉴权 client。"""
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


@pytest_asyncio.fixture
async def user(db):
    """创建测试用户，返回 user_id。业务模块测试均以此用户隔离。"""
    from app.models.user import User
    u = User(phone="13800000001", nickname="tester", status=1)
    db.add(u)
    await db.commit()
    return str(u.id)


@pytest_asyncio.fixture
async def client(db, user):
    """httpx AsyncClient + app：覆盖 get_current_user（返回测试 user_id）+ get_db（用 in-memory db）。
    用于 routes 层集成测试（带鉴权）。不触发 lifespan（不连 MySQL）。"""
    from httpx import AsyncClient, ASGITransport
    from app.main import app
    from app.utils.security import get_current_user
    from app.database.session import get_db

    async def override_db():
        yield db

    async def override_auth():
        return {"user_id": user, "type": "access"}

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_auth
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c
    finally:
        app.dependency_overrides.clear()
