"""smoke：验证 pytest + conftest fixture 能跑起来。"""


async def test_db_select_one(db):
    from sqlalchemy import text
    result = await db.execute(text("SELECT 1"))
    assert result.scalar() == 1


def test_models_importable():
    """所有 model 能 import（BaseModel 继承链没断）。"""
    from app.models import Ticket, Trip, ReimbursementEntity, DuplicateBlacklist, User
    assert Ticket is not None
    assert User is not None
