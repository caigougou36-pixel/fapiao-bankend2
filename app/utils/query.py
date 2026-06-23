"""查询工具：分页、用户归属、可见性过滤。所有业务 service 复用，避免散落手写。"""
from sqlalchemy import Select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException


async def paginate(db: AsyncSession, stmt: Select, page: int = 1, page_size: int = 20):
    """分页查询。返回 (items, total, page, page_size, total_pages)，共 5 个值。

    工具函数用普通默认值，**不用 FastAPI 的 Query()**——Query 只在路由签名里生效，
    直接调用 paginate() 会拿到 Query 对象而非数字。范围校验由路由层 Query(ge=1, le=100) 声明，
    这里再加一道防御。
    """
    if page < 1 or page_size < 1 or page_size > 100:
        raise ValueError("page >= 1 且 1 <= page_size <= 100")
    total = (await db.execute(Select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    offset = (page - 1) * page_size
    items = list((await db.execute(stmt.offset(offset).limit(page_size))).scalars().all())
    total_pages = (total + page_size - 1) // page_size
    return items, total, page, page_size, total_pages


def filter_visible(stmt: Select, model_cls) -> Select:
    """对 SoftDeleteModel 派生表过滤 deleted_at IS NULL。

    仅过滤单表墓碑；多表 JOIN 时调用方需对每个 SoftDeleteModel 分别调用，
    否则未过滤表的墓碑会泄漏。
    """
    if not hasattr(model_cls, "deleted_at"):
        raise ValueError(f"{model_cls.__name__} 没有 deleted_at 字段，不能调用 filter_visible")
    return stmt.where(model_cls.deleted_at.is_(None))


def require_user_id(current_user) -> str:
    """从依赖注入的 current_user 提取 user_id（支持 dict 或对象）。None/空抛 401。

    get_current_user 返回 dict {"user_id","type"}；测试可能传对象。两者都兼容。
    """
    if not current_user:
        raise HTTPException(status_code=401, detail="未登录")
    if isinstance(current_user, dict):
        uid = current_user.get("user_id")
    else:
        uid = getattr(current_user, "id", None) or getattr(current_user, "user_id", None)
    if not uid:
        raise HTTPException(status_code=401, detail="未登录")
    return str(uid)
