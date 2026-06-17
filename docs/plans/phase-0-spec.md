# 后端阶段 0：地基建设 设计 spec

> **For agentic workers:** 本文档是后端阶段 0（地基）的权威设计。阶段 1 所有 subagent 必须遵守本文档的契约，不可自行变更。

**Goal:** 为后端 6 个业务模块（entity/ticket/trip/file/settings/sync）并行开发扫清依赖，冻结共享契约，提供统一的字段规范、枚举映射、响应规范、通用工具。

**Architecture:** 沿用现有 FastAPI 分层（routes→services→models→schemas）。阶段 0 不实现任何业务接口，只做地基：调整 BaseModel、新增枚举常量、统一响应格式、补齐通用查询工具、产出契约冻结文档。

**Tech Stack:** FastAPI, SQLAlchemy 2.0 async, Pydantic V2, pytest, httpx, aiosqlite, MySQL 9.0（集成测试用）

**权威文档：** 本 spec 与 `Docs/施工排期表.md §阶段 0` + `Docs/施工图纸.md §四/§十二/§十三` 对齐，**取代** 早期草案 `backend/docs/plans/backend-phase-6a-foundation.md`（该文档仅作代码示例参考，不再作为权威）。

---

## 一、现状基线（摸底结论）

### 已就位（无需改动）

| 项目 | 现状 |
|---|---|
| FastAPI 骨架 | `app/main.py` + 路由注册 + 中间件（CORS/Logging/Exception）|
| 异步引擎 | `app/database/session.py`（async_engine + sync_engine）|
| 配置管理 | `app/config/settings.py`（BaseSettings + validate_settings）|
| JWT 认证 | `app/utils/security.py` + `app/services/auth.py`（5 个 `/api/v1/auth/*` 接口）|
| 文件存储抽象 | `app/utils/file_storage.py`（local / OSS 双模式）|
| 响应包装 | `app/utils/response.py`（success / error 辅助函数）|
| SQLAdmin | 6 个视图（User/Ticket/Trip/Entity/Blacklist/UserSettings）|

### 待补齐（阶段 0 目标）

| 项目 | 现状 | 阶段 0 改动 |
|---|---|---|
| `deleted_at` 字段 | 全无（用 `is_deleted: Integer`）| 4 张业务表加 `deleted_at: DateTime`，移除 `is_deleted` |
| `trip_type` 字段 | 无 | Trip 表加 `trip_type` |
| `entity_id` 字段（blacklist）| 无 | DuplicateBlacklist 表加 `entity_id` + 索引 |
| `images` 字段（JSON）| 无（Ticket 只有 `image_paths: Text` 存 JSON 字符串）| Ticket 表加 `images: JSON`（保留 `image_paths` 兼容）|
| 枚举映射工具 | 无 | 新建 `app/utils/enum_mapping.py` |
| 统一响应规范 | `PageResponse` 字段是 snake_case | 改 camelCase（`pageSize` / `totalPages`）|
| 分页工具 | 无 | 新建 `app/utils/query.py` |
| 用户归属工具 | 散落在各 service 内手写 | 集中到 `app/utils/query.py` |
| `deleted_at IS NULL` 过滤器 | 无 | 集中到 `app/utils/query.py` |
| 查重工具 | 无 | 新建 `app/services/duplicate.py`（基础查询函数）|
| 测试基础设施 | 无 tests 目录 | 新建 pytest + httpx + aiosqlite 栈 |
| 契约冻结文档 | 散落在 Docs/ 多份文档 | 新建 `backend/docs/plans/phase-0-contract.md` 单一权威 |
| Alembic 迁移 | 无 | **不引入**，用手工 SQL（`scripts/migrations/` 目录）|

---

## 二、5 个工作项详细设计

### 工作项 0a：数据库字段迁移

**目标：** 4 张业务表（Ticket/Trip/ReimbursementEntity/DuplicateBlacklist）补齐 iOS 同步所需字段，与 `Docs/施工图纸.md §四 后端字段对齐` 对齐。

#### 字段策略（双轨制）

**业务表（4 张）：迁移到 `deleted_at`，移除 `is_deleted`**

| 表 | 改动 |
|---|---|
| `tickets` | 加 `deleted_at: DateTime NULL`；移除 `is_deleted`；加 `images: JSON NULL`（保留 `image_paths: Text`）|
| `trips` | 加 `deleted_at: DateTime NULL`；加 `trip_type: VARCHAR(50) DEFAULT 'business'`；移除 `is_deleted` |
| `reimbursement_entities` | 加 `deleted_at: DateTime NULL`；移除 `is_deleted` |
| `duplicate_blacklist` | 加 `deleted_at: DateTime NULL`；加 `entity_id: VARCHAR(36) NULL + INDEX idx_entity_id`；移除 `is_deleted` |

**用户相关表（3 张）：保留 `is_deleted`**

| 表 | 改动 |
|---|---|
| `users` | 无改动（保留 `is_deleted`）|
| `sms_codes` | 无改动 |
| `user_settings` | 无改动 |

**理由：** `Docs/施工图纸.md §十三 禁区第 7 条` 字面要求"同步业务查询统一以 `deleted_at` 为准"，只约束业务表查询；用户/auth 表不参与同步业务，且 auth 模块（19 项安全修复）已依赖 `is_deleted`，不动避免破坏。

**BaseModel 调整方案：**

```python
# app/database/base.py
class BaseModel(Base):
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
    # 移除 is_deleted（已继承的字段，需要各表显式声明）
```

**问题：** 现有 BaseModel 把 `is_deleted` 作为通用字段继承给所有表，移除会破坏 auth 相关表。

**解决：** 拆 BaseModel 为两层：

```python
class BaseModel(Base):
    """所有表的基类：只有 id + created_at + updated_at"""
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

class SoftDeleteModel(BaseModel):
    """业务表基类：加 deleted_at（软删除时间戳）"""
    __abstract__ = True
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

class LegacySoftDeleteModel(BaseModel):
    """用户/auth 表基类：保留 is_deleted（兼容 auth 模块）"""
    __abstract__ = True
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, index=True)
```

业务表 4 张继承 `SoftDeleteModel`；用户表 3 张继承 `LegacySoftDeleteModel`。

#### 数据库迁移脚本

**新建 `backend/scripts/migrations/001_sync_fields.sql`：**

```sql
-- 阶段 0a 字段迁移：业务表加 deleted_at / trip_type / entity_id / images
-- 注意：移除 is_deleted 列前，必须确认该表所有行 is_deleted = 0（无软删数据）

-- 1. tickets 表
ALTER TABLE tickets ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE tickets ADD COLUMN images JSON NULL DEFAULT NULL COMMENT '图片对象数组（ReceiptImage JSON）';
CREATE INDEX idx_tickets_deleted_at ON tickets(deleted_at);
ALTER TABLE tickets DROP COLUMN is_deleted;

-- 2. trips 表
ALTER TABLE trips ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE trips ADD COLUMN trip_type VARCHAR(50) DEFAULT 'business' COMMENT '出差类型' AFTER entity_id;
CREATE INDEX idx_trips_deleted_at ON trips(deleted_at);
ALTER TABLE trips DROP COLUMN is_deleted;

-- 3. reimbursement_entities 表
ALTER TABLE reimbursement_entities ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
CREATE INDEX idx_entities_deleted_at ON reimbursement_entities(deleted_at);
ALTER TABLE reimbursement_entities DROP COLUMN is_deleted;

-- 4. duplicate_blacklist 表
ALTER TABLE duplicate_blacklist ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE duplicate_blacklist ADD COLUMN entity_id VARCHAR(36) NULL DEFAULT NULL COMMENT '报销主体ID' AFTER user_id;
CREATE INDEX idx_blacklist_deleted_at ON duplicate_blacklist(deleted_at);
CREATE INDEX idx_blacklist_entity_id ON duplicate_blacklist(entity_id);
ALTER TABLE duplicate_blacklist DROP COLUMN is_deleted;
```

**同步更新 `backend/scripts/init_db.sql`：** 让新装环境直接建最新 schema（含 `deleted_at` / `trip_type` / `entity_id` / `images`），无 `is_deleted` 字段（业务表）。

#### 文件清单

- 修改：`backend/app/database/base.py`（拆 BaseModel / SoftDeleteModel / LegacySoftDeleteModel）
- 修改：`backend/app/models/ticket.py`（Ticket 改继承 SoftDeleteModel，加 `images` 字段）
- 修改：`backend/app/models/ticket.py`（ReimbursementEntity / Trip / DuplicateBlacklist 改继承 SoftDeleteModel，加对应字段）—— **或拆分到独立文件**（参考 plans 版 Task 0）
- 修改：`backend/app/models/user.py`（User 改继承 LegacySoftDeleteModel）
- 修改：`backend/app/models/user_settings.py`（UserSettings 改继承 LegacySoftDeleteModel）
- 修改：`backend/app/models/sms_code.py`（SmsCode 改继承 LegacySoftDeleteModel）
- 新建：`backend/scripts/migrations/001_sync_fields.sql`
- 修改：`backend/scripts/init_db.sql`

**模型拆分决策（必须做）：** 当前 `app/models/ticket.py` 一个文件挤了 4 个类（Ticket/ReimbursementEntity/Trip/DuplicateBlacklist），阶段 1 各业务模块要独立维护自己的 model，必须拆分为 4 个独立文件：
- 保留 `app/models/ticket.py`（只含 Ticket）
- 新建 `app/models/reimbursement_entity.py`
- 新建 `app/models/trip.py`
- 新建 `app/models/duplicate_blacklist.py`
- 修改 `app/models/__init__.py` 统一导出，保持现有 `from app.models.ticket import ReimbursementEntity` 等导入路径仍可工作（向后兼容）

**理由：** 阶段 1 是 6 路并行，每个 subagent 负责一个模块，必须能独立修改自己的 model 文件，避免 4 个 subagent 同时改 `ticket.py` 引起 merge conflict。

#### 验收

- `pytest tests/` 通过（含新增的模型字段测试）
- `mysql -u root -p < scripts/init_db.sql` 在新 MySQL 实例成功建库
- `mysql -u root -p existing_db < scripts/migrations/001_sync_fields.sql` 在已有数据库成功迁移
- SQLAdmin 后台 4 张业务表显示新字段
- `app/database/base.py` 三层基类清晰，无重复字段

---

### 工作项 0b：枚举映射工具

**目标：** 集中管理业务枚举常量，提供 int ↔ 字符串映射，与 iOS `TicketStatus.rawValue` / `ExpenseCategory.rawValue` 对齐。

**位置：** `backend/app/utils/enum_mapping.py`（按施工排期表 §0b 要求，**不放 `schemas/`**，因为这是工具不是 Pydantic schema）

#### 设计

```python
# app/utils/enum_mapping.py
"""业务枚举常量与映射工具。
对齐 Docs/FOUNDATION.md §2.1 (TicketStatus) / §3.4 (ExpenseCategory) /
§4 (EntityType) / §5 (TripType)，以及 iOS Swift enum rawValue。
"""

# === TicketStatus（FOUNDATION §2.1，7 态）===
TICKET_STATUS_TO_INT = {
    "unreimbursed": 0,    # 未报销
    "exported": 1,        # 已导出
    "reimbursed": 2,      # 已报销
    "voided": 3,          # 已作废
    "pendingReceipt": 4,  # 待补票
    "pendingConfirm": 5,  # 待确认
    "noReceipt": 6,       # 无票
}
INT_TO_TICKET_STATUS = {v: k for k, v in TICKET_STATUS_TO_INT.items()}

# === ExpenseCategory（FOUNDATION §3.4，5 类）===
EXPENSE_CATEGORY_TO_INT = {
    "transport": 0,  # 交通
    "hotel": 1,      # 住宿
    "dining": 2,     # 餐饮
    "office": 3,     # 办公
    "other": 4,      # 其他
}
INT_TO_EXPENSE_CATEGORY = {v: k for k, v in EXPENSE_CATEGORY_TO_INT.items()}

# === EntityType（FOUNDATION §4）===
ENTITY_TYPE_TO_INT = {
    "personal": 0,    # 个人
    "company": 1,     # 公司
    "project": 2,     # 项目
}
INT_TO_ENTITY_TYPE = {v: k for k, v in ENTITY_TYPE_TO_INT.items()}

# === TripType（FOUNDATION §5）===
TRIP_TYPE_TO_INT = {
    "business": 0,    # 出差
    "training": 1,    # 培训
    "meeting": 2,     # 会议
    "other": 3,       # 其他
}
INT_TO_TRIP_TYPE = {v: k for k, v in TRIP_TYPE_TO_INT.items()}

# === 状态转换白名单（FOUNDATION §2.2）===
# key = from_status, value = 允许的 to_status 列表
TICKET_STATUS_TRANSITIONS = {
    "unreimbursed": ["exported", "voided", "pendingReceipt", "noReceipt"],
    "exported": ["reimbursed", "voided"],
    "reimbursed": [],  # 终态，不可再转
    "voided": [],      # 终态
    "pendingReceipt": ["unreimbursed", "noReceipt"],
    "pendingConfirm": ["unreimbursed", "exported", "voided"],
    "noReceipt": ["unreimbursed"],  # 补票后回到未报销
}

def can_transition(from_status: str, to_status: str) -> bool:
    """检查状态转换是否合法。"""
    allowed = TICKET_STATUS_TRANSITIONS.get(from_status, [])
    return to_status in allowed

def status_to_int(status: str) -> int:
    """状态字符串转 DB int。未知状态抛 ValueError。"""
    if status not in TICKET_STATUS_TO_INT:
        raise ValueError(f"未知 TicketStatus: {status}")
    return TICKET_STATUS_TO_INT[status]

def int_to_status(value: int) -> str:
    """DB int 转状态字符串。未知值抛 ValueError。"""
    if value not in INT_TO_TICKET_STATUS:
        raise ValueError(f"未知 TicketStatus int: {value}")
    return INT_TO_TICKET_STATUS[value]
```

**关键决策：**

- **状态字符串 vs int：** API 层用字符串（与 iOS rawValue 一致），DB 层用 int（节省存储）。映射在 service 层完成，不在 schema 层。
- **白名单独立：** `TICKET_STATUS_TRANSITIONS` 单独定义，不在 enum 里硬编码。
- **未知值处理：** 抛 `ValueError`，让上层 service 转 `HTTPException(422)`。

#### 测试覆盖

- 7 种状态的字符串 ↔ int 双向映射
- 5 种 ExpenseCategory 映射
- 3 种 EntityType 映射
- 4 种 TripType 映射
- `can_transition` 覆盖白名单允许的所有合法路径 + 至少 3 条非法路径（如 `reimbursed → unreimbursed`）
- `status_to_int` / `int_to_status` 未知值抛 ValueError

#### 文件清单

- 新建：`backend/app/utils/enum_mapping.py`
- 新建：`backend/tests/test_enum_mapping.py`

#### 验收

- 单测覆盖率 100%（所有映射 + 白名单 + 边界）
- `pytest tests/test_enum_mapping.py` 通过
- `can_transition("reimbursed", "unreimbursed") == False`（终态保护）

---

### 工作项 0c：统一响应规范

**目标：** 修正 `PageResponse` 字段命名，对齐 iOS Swift DTO 的 camelCase。

#### 现状（不达标）

```python
# app/schemas/response.py
class PageResponse(BaseModel):
    items: list
    total: int = 0
    page: int = 1
    page_size: int = 20     # ❌ 应为 pageSize
    total_pages: int = 0    # ❌ 应为 totalPages
```

#### 修法（最小改动）

```python
# app/schemas/response.py
from pydantic import BaseModel, Field
from pydantic.alias_generators import to_camel
from typing import Any

class ResponseBase(BaseModel):
    code: int = 200
    msg: str = "操作成功"
    data: Any = None

class PageResponse(BaseModel):
    """分页响应。字段名 camelCase 对齐 iOS Swift DTO。"""
    model_config = {"alias_generator": to_camel, "populate_by_name": True}

    items: list[Any]
    total: int = 0
    page: int = 1
    page_size: int = Field(default=20, alias="pageSize")
    total_pages: int = Field(default=0, alias="totalPages")
```

**关键决策：**

- **用 `alias_generator=to_camel` 而不是硬改字段名：** Python 侧保持 snake_case（PEP 8），JSON 序列化时自动转 camelCase。两全其美。
- **`populate_by_name=True`：** 允许 Python 内部用 `page_size` 构造，外部 JSON 用 `pageSize` 接收。
- **`items: list[Any]`：** 替换原来的 `list`（Python 3.9+ 弃用警告）。

**ResponseBase 现状已达标，不动。**

#### ResponseBase 实际生效问题

探索发现：`app/utils/response.py` 的 `success()` / `error()` 直接返回 dict，**绕过 Pydantic 校验**，`ResponseBase` 实际没生效。

**修法（顺便修）：**

```python
# app/utils/response.py
from app.schemas.response import ResponseBase, PageResponse

def success(data: Any = None, msg: str = "操作成功") -> dict:
    """返回成功响应 dict（FastAPI 直接 return dict 会自动 JSON 序列化）。
    用 ResponseBase 校验字段完整性。"""
    return ResponseBase(code=200, msg=msg, data=data).model_dump(by_alias=True, exclude_none=True)

def error(code: int, msg: str) -> dict:
    return ResponseBase(code=code, msg=msg, data=None).model_dump(by_alias=True, exclude_none=True)

def success_page(items: list, total: int, page: int, page_size: int, total_pages: int) -> dict:
    """分页响应辅助。"""
    return PageResponse(items=items, total=total, page=page,
                        page_size=page_size, total_pages=total_pages
                        ).model_dump(by_alias=True, exclude_none=True)
```

#### 测试覆盖

- `ResponseBase(code=200, msg="OK", data={"k": "v"}).model_dump(by_alias=True)` 输出 `{code, msg, data}`
- `PageResponse(items=[1,2,3], total=3, page=1, page_size=20, total_pages=1).model_dump(by_alias=True)` 输出含 `pageSize` / `totalPages`（camelCase）
- `success({"k": "v"})` 返回 dict 含 `code/msg/data` 三键
- `success_page([], 0, 1, 20, 0)` 返回 dict 含 `items/total/page/pageSize/totalPages` 五键（camelCase）

#### 文件清单

- 修改：`backend/app/schemas/response.py`（PageResponse 加 alias_generator）
- 修改：`backend/app/utils/response.py`（success/error 走 Pydantic 校验，新增 success_page）
- 新建：`backend/tests/test_response.py`

#### 验收

- 现有 5 个 auth 接口返回的 JSON 字段不变（仍为 `{code, msg, data}`）
- 新增分页接口（阶段 1 用）返回 `{items, total, page, pageSize, totalPages}` camelCase
- `pytest tests/test_response.py` 通过
- 现有 auth 单测（如果有）不挂

---

### 工作项 0d：通用工具函数

**目标：** 提供分页参数解析、用户归属校验、`deleted_at IS NULL` 过滤、查重 SQL 工具。所有业务 service 复用，避免散落手写。

#### 设计

新建 `backend/app/utils/query.py`：

```python
"""查询工具：分页、用户归属、可见性过滤。"""
from sqlalchemy import Select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Query, HTTPException

async def paginate(
    db: AsyncSession,
    stmt: Select,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> tuple[list, int, int, int]:
    """分页查询。返回 (items, total, page, page_size, total_pages)。"""
    # 计算总数
    count_stmt = Select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # 分页
    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)
    items = list((await db.execute(stmt)).scalars().all())

    total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
    return items, total, page, page_size, total_pages

def filter_visible(stmt: Select, model_cls) -> Select:
    """对 SoftDeleteModel 派生表过滤 deleted_at IS NULL。"""
    if not hasattr(model_cls, 'deleted_at'):
        raise ValueError(f"{model_cls.__name__} 没有 deleted_at 字段，不能调用 filter_visible")
    return stmt.where(model_cls.deleted_at.is_(None))

def require_user_id(current_user) -> str:
    """从 FastAPI 依赖注入的 current_user 提取 user_id 并校验非空。"""
    if not current_user or not getattr(current_user, "id", None):
        raise HTTPException(status_code=401, detail="未登录")
    return str(current_user.id)
```

新建 `backend/app/services/duplicate.py`（仅基础查询函数，业务逻辑在阶段 1 的 ticket 模块）：

```python
"""查重基础查询工具。
精确查重：相同 entity_id + invoice_number。
疑似查重：相同 entity_id + amount（Decimal 精确）+ expense_date（同日）。
黑名单查重：invoice_number 在 duplicate_blacklist 且未过期。
"""
from sqlalchemy import Select
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from datetime import date

async def find_exact_duplicate(
    db: AsyncSession,
    Ticket_cls,
    user_id: str,
    entity_id: str | None,
    invoice_number: str,
    exclude_id: str | None = None,
) -> list:
    """精确查重：同用户 + 同主体 + 同发票号 + 未删除。"""
    stmt = Select(Ticket_cls).where(
        Ticket_cls.user_id == user_id,
        Ticket_cls.entity_id == entity_id,
        Ticket_cls.invoice_number == invoice_number,
        Ticket_cls.deleted_at.is_(None),
    )
    if exclude_id:
        stmt = stmt.where(Ticket_cls.id != exclude_id)
    return list((await db.execute(stmt)).scalars().all())

async def find_fuzzy_duplicates(
    db: AsyncSession,
    Ticket_cls,
    user_id: str,
    entity_id: str | None,
    amount: Decimal,
    expense_date: date,
    exclude_id: str | None = None,
) -> list:
    """疑似查重：同用户 + 同主体 + 同金额（精确）+ 同日期 + 未删除。"""
    stmt = Select(Ticket_cls).where(
        Ticket_cls.user_id == user_id,
        Ticket_cls.entity_id == entity_id,
        Ticket_cls.amount == amount,
        func.date(Ticket_cls.expense_date) == expense_date,
        Ticket_cls.deleted_at.is_(None),
    )
    if exclude_id:
        stmt = stmt.where(Ticket_cls.id != exclude_id)
    return list((await db.execute(stmt)).scalars().all())

async def find_blacklist_match(
    db: AsyncSession,
    Blacklist_cls,
    user_id: str,
    invoice_number: str,
) -> list:
    """黑名单查重：发票号在有效期内的黑名单。

    expires_at NULL 视为"永不过期"（与 iOS 端 DuplicateBlacklist.expiresAt
    改 Optional 后的行为对齐，migration 回填前的临时状态也走这个分支）。
    """
    from datetime import datetime
    now = datetime.utcnow()
    stmt = Select(Blacklist_cls).where(
        Blacklist_cls.user_id == user_id,
        Blacklist_cls.invoice_number == invoice_number,
        Blacklist_cls.deleted_at.is_(None),
    ).where(
        (Blacklist_cls.expires_at > now) | (Blacklist_cls.expires_at.is_(None))
    )
    return list((await db.execute(stmt)).scalars().all())
```

**关键决策：**

- **查重函数接受 `Ticket_cls` / `Blacklist_cls` 作为参数：** 避免 service 层循环依赖（`duplicate.py` 不 import model），调用方（阶段 1 的 ticket service）传入 model 类。
- **不使用 ForcedUnwrap：** 学习 iOS 端 SwiftData #Predicate 教训，所有查询用 `.is_(None)` 显式表达 IS NULL。
- **`func.date(expense_date)`：** 跨数据库兼容（MySQL / SQLite 都支持），避免 datetime vs date 类型差异。
- **黑名单 expires_at 兼容 NULL：** 与 iOS 端 DuplicateBlacklist.expiresAt 改 Optional 后的行为一致（NULL 视为"永不过期"）。

#### 测试覆盖

- `paginate` 默认参数 / 自定义参数 / 越界（page < 1 抛错 / page_size > 100 抛错）
- `filter_visible` 过滤掉 `deleted_at != None` 的行
- `filter_visible` 对没有 `deleted_at` 字段的 model 抛 ValueError
- `require_user_id` 正常返回 / current_user 为 None 抛 401
- `find_exact_duplicate` 命中 / 不命中（不同 entity / 不同 invoice / 已删除）
- `find_fuzzy_duplicates` 命中 / 不命中（不同金额 / 不同日期）
- `find_blacklist_match` 命中（未过期）/ 不命中（已过期）/ 命中（expires_at NULL，永不过期）

#### 文件清单

- 新建：`backend/app/utils/query.py`
- 新建：`backend/app/services/duplicate.py`
- 新建：`backend/tests/test_query_utils.py`
- 新建：`backend/tests/test_duplicate_query.py`

#### 验收

- `pytest tests/test_query_utils.py tests/test_duplicate_query.py` 通过
- 内存 SQLite + 测试 fixture 工作正常

---

### 工作项 0e：契约冻结文档

**目标：** 产出阶段 1 所有 subagent 必读的单一权威文档，禁止偏离。

**位置：** `backend/docs/plans/phase-0-contract.md`

**内容大纲：**

```markdown
# 后端阶段 1 施工契约（冻结）

> 阶段 1 所有 subagent 必读，禁止偏离。如发现契约不可行，必须先回到主会话修订本文档，再继续开发。

## 1. API 路径（摘自 Docs/施工图纸.md §四）

### Auth（已就位）
- POST /api/v1/auth/sms/send
- POST /api/v1/auth/login/sms
- POST /api/v1/auth/login/wechat（501 NotImplemented）
- POST /api/v1/auth/refresh
- POST /api/v1/auth/logout
- GET /api/v1/me（待阶段 1 补）

### Entity
- GET /api/v1/entities
- POST /api/v1/entities
- PUT /api/v1/entities/{id}
- DELETE /api/v1/entities/{id}
- GET /api/v1/entities/{id}/check-delete

### Ticket
- GET /api/v1/tickets
- POST /api/v1/tickets
- GET /api/v1/tickets/{id}
- PUT /api/v1/tickets/{id}
- DELETE /api/v1/tickets/{id}
- PATCH /api/v1/tickets/{id}/status
- PATCH /api/v1/tickets/batch-status
- POST /api/v1/tickets/duplicate-check

### Trip
- GET /api/v1/trips
- POST /api/v1/trips
- GET /api/v1/trips/{id}
- PUT /api/v1/trips/{id}
- DELETE /api/v1/trips/{id}
- GET /api/v1/trips/{id}/tickets
- PATCH /api/v1/tickets/{id}/link-trip

### File
- POST /api/v1/files/upload
- DELETE /api/v1/files/{id}

### Settings
- GET /api/v1/settings
- PUT /api/v1/settings

### Sync
- GET /api/v1/sync/bootstrap
- GET /api/v1/sync/changes?since={cursor}
- POST /api/v1/sync/push

## 2. 数据格式约定（摘自 Docs/施工图纸.md §十二）

[完整表格：日期时间 / 金额 / 枚举 / 空值 / JSON 命名 / 分页 / 认证 / ID]

## 3. 响应格式（摘自 0c）

- ResponseBase: {code, msg, data}
- PageResponse: {items, total, page, pageSize, totalPages}
- 字段 camelCase

## 4. 枚举常量（摘自 0b）

[7 种 TicketStatus + 5 种 ExpenseCategory + 3 种 EntityType + 4 种 TripType + 状态转换白名单]

## 5. 错误码映射

[HTTP 状态码 + 业务码完整表]

## 6. deleted_at 语义

- 业务表：deleted_at IS NULL = 可见，deleted_at != NULL = 软删除（墓碑）
- 用户表：保留 is_deleted（auth 模块用）
- 墓碑格式（sync push 携带）：{type, id, deletedAt}

## 7. 用户归属过滤

所有业务查询必须 `WHERE user_id = current_user.id`，用 `require_user_id()` 工具提取。

## 8. ID 策略

UUID 小写 36 字符（CHAR(36)），前端生成，后端不自动生成（除非前端未提供）。

## 9. 金额传输

字符串 "123.45"，后端 Decimal(12,2) 存储。

## 10. Service 最小协议（仅 sync 依赖）

各模块必须提供：
- `list_all_by_user(user_id) -> List[Model]`：供 sync bootstrap/changes 聚合
- `apply_pushed_change(payload: dict) -> Model`：供 sync push 写入

各模块内部的 create / update / delete 签名自由，不强制统一。

## 11. AI 施工禁区（摘自 Docs/施工图纸.md §十三）

[9 条完整禁区]
```

**关键决策：**

- **位置在 `backend/docs/plans/`：** 与 spec 同级，方便 subagent 用相对路径读取。
- **不重复 iOS 端的契约（避免双向维护）：** 直接摘录 + 指向权威源（Docs/施工图纸.md / Docs/数据库设计.md）。
- **必读性 > 完整性：** 文档长度控制在 300-500 行，subagent 一次性读完。
- **冻结即不可变：** 阶段 1 启动后，本文档不再修改。如发现契约不可行，必须先回到主会话修订本文档，再继续开发。

#### 文件清单

- 新建：`backend/docs/plans/phase-0-contract.md`

#### 验收

- 文档长度 300-500 行
- 覆盖 11 个章节（见大纲）
- 主会话 + 至少 1 个 subagent 试读后无歧义
- 引用的路径 / 字段名与 `Docs/施工图纸.md` / `Docs/数据库设计.md` / iOS 端 DTO 一致

---

## 三、执行顺序

严格串行（subagent-driven-development）：

```
0a 字段迁移
  ↓（必须先有 deleted_at 字段，0d 的 filter_visible 才能跑）
0b 枚举映射
  ↓（独立，无依赖，但放这里方便 0c 的测试用）
0c 响应规范
  ↓（0d 的 success_page 会用 PageResponse）
0d 通用工具
  ↓（依赖 0a 的 deleted_at + 0c 的 PageResponse）
0e 契约冻结文档
  ↓（依赖前面 4 项的实现细节都定型）
```

每个工作项派一个 implementer subagent + spec reviewer + code quality reviewer。

**预估 commit 数：** 5 个（每工作项 1 个）+ 可能的小修 commit。

---

## 四、红线与禁区

### 引用 Docs/施工图纸.md §十三 全部 9 条

1. 不要让 View 直接调用后端 API（前端禁区，本文档无关）
2. 不要让 SyncService 绕过 Repository 直接写 SwiftData（前端禁区）
3. 不要把远端拉取的数据标 dirty（前端禁区）
4. **不要直接 hard delete 用户删除的数据**（后端业务模块必须 soft delete）
5. **不要让 `POST /tickets` 绕过查重**（ticket 模块阶段 1 实现时强制调用 `find_exact_duplicate`）
6. 不要用两个数组维护图片本地路径和远端 URL 的对应关系（前端禁区）
7. **不要同时使用 `is_deleted` 和 `deleted_at` 两套可见性规则**（业务表统一用 `deleted_at`，用户表保留 `is_deleted`，互不交叉）
8. **不要在普通状态接口里随意开放 `exported` 状态转换**（ticket 模块阶段 1 用 `can_transition` 守护）
9. 不要把 Loading/Error/Empty 视觉打磨阻塞主链路（前端禁区）

### 本阶段独有禁区

10. **不要引入 Alembic**：用手工 SQL 迁移（`scripts/migrations/`）。
11. **不要改 auth 模块的 `is_deleted` 依赖**：auth 模块（routes/auth.py / services/auth.py / utils/security.py）的 19 项安全修复已依赖 `is_deleted`，阶段 0 不动 auth。
12. **不要在阶段 0 实现业务接口**：6 个业务模块的路由 / schema / service 全部留到阶段 1，本阶段只做地基。
13. **不要修改 iOS 仓库**：本阶段所有改动在 `backend/` 独立 git 仓库，不涉及 `发票报销/` 主仓库。

---

## 五、风险与缓解

| 风险 | 缓解 |
|---|---|
| 字段迁移破坏 auth 模块 | BaseModel 拆三层，用户表保留 `is_deleted`；auth 模块完全不改动 |
| `is_deleted → deleted_at` 数据迁移丢数据 | 迁移 SQL 必须先 SELECT 检查 `is_deleted = 1` 的行数，确认 0 或可丢弃后再 DROP COLUMN |
| SQLite 单测与 MySQL 行为差异（JSON / DateTime / collation） | 关键路径（查重 / deleted_at 过滤 / UUID 大小写）补 MySQL 集成测试（Docker compose）|
| 枚举白名单与 iOS 端不一致 | `can_transition` 的允许路径必须与 `Docs/FOUNDATION.md §2.2` 字面对齐 |
| 契约文档与代码不同步 | 契约文档引用路径而非复述，代码变更时文档自动指向最新源 |
| 阶段 1 subagent 不读契约 | 主会话在派发每个阶段 1 任务时，prompt 必须显式包含"必读 `backend/docs/plans/phase-0-contract.md`"|

---

## 六、验收

阶段 0 完成的标志：

- [ ] 0a：4 张业务表 schema 已迁移，`scripts/init_db.sql` + `scripts/migrations/001_sync_fields.sql` 都能跑通
- [ ] 0b：`app/utils/enum_mapping.py` 单测覆盖率 100%
- [ ] 0c：`PageResponse` 输出 camelCase，`success` / `error` / `success_page` 工具就位
- [ ] 0d：`app/utils/query.py` + `app/services/duplicate.py` 单测全绿
- [ ] 0e：`backend/docs/plans/phase-0-contract.md` 完成，主会话评审通过
- [ ] 现有 5 个 auth 接口回归测试不挂
- [ ] backend 仓库新增 5 个 commit（每工作项 1 个）
- [ ] 阶段 1 启动条件就绪：6 个业务模块可以并行开发

---

## 七、下一步

阶段 0 完成后，启动阶段 1（详见 `Docs/施工排期表.md §阶段 1`）：

- 批次 A：entity / ticket / trip / file / settings 5 路并行
- 批次 B：sync skeleton → sync integration

每个模块在阶段 0 地基上独立开发，强制遵守 `phase-0-contract.md`。
