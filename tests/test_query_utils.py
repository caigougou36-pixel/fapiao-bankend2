"""query.py 单测：paginate（分页+越界）/ filter_visible（deleted_at 可见性）/ require_user_id。"""
import pytest
from sqlalchemy import select
from app.utils.query import paginate, filter_visible, require_user_id
from app.models.ticket import Ticket


async def test_paginate_basic(db):
    db.add_all([Ticket(user_id="u1", entity_id="e1", amount=10) for _ in range(3)])
    await db.commit()
    items, total, page, page_size, total_pages = await paginate(db, select(Ticket), 1, 2)
    assert total == 3 and len(items) == 2 and total_pages == 2


async def test_paginate_invalid(db):
    with pytest.raises(ValueError):
        await paginate(db, select(Ticket), 0, 10)   # page < 1
    with pytest.raises(ValueError):
        await paginate(db, select(Ticket), 1, 200)  # page_size > 100


async def test_filter_visible_excludes_deleted(db):
    t1 = Ticket(user_id="u1", entity_id="e1", amount=10)  # deleted_at=None
    t2 = Ticket(user_id="u1", entity_id="e1", amount=20)
    t2.deleted_at = __import__("datetime").datetime.now()  # 软删
    db.add_all([t1, t2])
    await db.commit()
    visible = filter_visible(select(Ticket), Ticket)  # 同步函数，不能 await
    rows = list((await db.execute(visible)).scalars().all())
    assert len(rows) == 1 and rows[0].id == t1.id


def test_filter_visible_rejects_no_deleted_at():
    class NoDel:
        pass
    # 用 select(1) 构造合法 stmt——不能用 select(NoDel)，后者会在进入函数前抛 ArgumentError（非 ValueError）
    with pytest.raises(ValueError):
        filter_visible(select(1), NoDel)


def test_require_user_id_ok():
    class U:
        id = "abc"
    assert require_user_id(U()) == "abc"


def test_require_user_id_none():
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e:
        require_user_id(None)
    assert e.value.status_code == 401
