# Phase 0 后端地基 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans` 逐任务实现。步骤用 `- [ ]` 复选框跟踪。

**Goal:** 为后端 6 个业务模块（entity/ticket/trip/file/settings/sync）并行开发扫清依赖，冻结共享契约，提供统一的字段规范、枚举校验、响应规范、通用查询/查重工具。

**Architecture:** 沿用现有 FastAPI 分层（routes→services→models→schemas）。阶段 0 不实现任何业务接口，只做地基：拆 BaseModel、统一枚举字符串存储、统一响应格式、补齐通用工具、产出契约冻结文档。

**Tech Stack:** FastAPI, SQLAlchemy 2.0 async, Pydantic V2, pytest, pytest-asyncio, httpx, aiosqlite（单测）, MySQL 9.6（集成）

**权威依据:** `backend/docs/plans/phase-0-spec.md`（已定稿，本计划是其可执行分解）。枚举值严格对齐 iOS `DengDengXiaoPiao/Models/Enums.swift`；状态转换白名单对齐 `Docs/FOUNDATION.md §2.2`。

---

## 文件结构总览

**新建：**
- `backend/tests/conftest.py` — pytest 共享 fixture（内存 SQLite、AsyncSession、事务回滚）
- `backend/pyproject.toml` — pytest/pytest-asyncio 配置
- `backend/app/utils/enum_mapping.py` — 枚举校验集 + 状态转换白名单
- `backend/app/utils/query.py` — 分页/可见性过滤/用户归属工具
- `backend/app/services/duplicate.py` — 查重基础查询
- `backend/app/models/reimbursement_entity.py` — 从 ticket.py 拆出
- `backend/app/models/trip.py` — 从 ticket.py 拆出
- `backend/app/models/duplicate_blacklist.py` — 从 ticket.py 拆出
- `backend/scripts/migrations/001_sync_fields.sql` — 字段迁移脚本
- `backend/docs/plans/phase-0-contract.md` — 阶段 1 契约（冻结）
- 各 `backend/tests/test_*.py`

**修改：**
- `backend/app/database/base.py` — BaseModel 拆三层
- `backend/app/models/ticket.py` — 只留 Ticket，改继承 + status 字符串 + images
- `backend/app/models/{user,sms_code,user_settings}.py` — 改继承 UserBaseModel
- `backend/app/models/__init__.py` — 统一导出（向后兼容）
- `backend/app/admin/views.py` — column_list 同步新字段
- `backend/app/schemas/response.py` — PageResponse camelCase
- `backend/app/utils/response.py` — success/error/success_page 走 Pydantic
- `backend/scripts/init_db.sql` — 建最新 schema

**执行顺序:** Task 0（测试基建）→ Task 1-8（0a 字段迁移）→ Task 9（0b 枚举）→ Task 10（0c 响应）→ Task 11-12（0d 工具）→ Task 13（0e 契约）→ Task 14（总验收）。严格串行。

---

## Task 0: pytest 测试基建（前置，0a 第一步）

> 0a/0b/0c/0d 验收都依赖测试能跑，必须最先建。

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`

- [ ] **Step 1: 写 pyproject.toml（pytest 配置）**

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
python_files = "test_*.py"
```

- [ ] **Step 2: 装 pytest 测试依赖**

Run: `backend/.venv/bin/pip install pytest pytest-asyncio httpx aiosqlite`
Expected: Successfully installed ...

- [ ] **Step 3: 写 conftest.py（内存 SQLite + AsyncSession + 事务回滚隔离）**

```python
# backend/tests/conftest.py
"""pytest 共享 fixture：内存 SQLite + 每测事务回滚隔离。"""
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.database.base import Base
# 导入所有 model 让 create_all 能建全部表
from app.models import ticket, user, sms_code, user_settings  # noqa: F401


@pytest_asyncio.fixture
async def engine():
    """每测一个全新内存 SQLite 引擎。"""
    eng = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db(engine):
    """每测一个独立 session（用 SAVEPOINT 实现事务回滚隔离）。"""
    async with engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(bind=conn, expire_on_commit=False)
        # SQLite 不支持 SAVEPOINT 嵌套事务时，退化为直接用连接
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()
```

- [ ] **Step 4: 建 tests/__init__.py（空文件）**

- [ ] **Step 5: 验证 pytest 能跑（写一个 dummy 测试）**

Create `backend/tests/test_smoke.py`:
```python
async def test_smoke(db):
    """验证 fixture 能起来。"""
    from sqlalchemy import text
    result = await db.execute(text("SELECT 1"))
    assert result.scalar() == 1
```

Run: `cd backend && .venv/bin/pytest tests/test_smoke.py -v`
Expected: 1 passed

- [ ] **Step 6: Commit**

```bash
git -C backend add tests/ pyproject.toml
git -C backend commit -m "test(phase-0): pytest 基建（conftest + 内存 SQLite fixture）"
```

---

## Task 1: BaseModel 三层拆分

**Files:**
- Modify: `backend/app/database/base.py`

- [ ] **Step 1: 重写 base.py（BaseModel + SoftDeleteModel + UserBaseModel）**

```python
# backend/app/database/base.py
"""数据库模型基类。三层：
- BaseModel：id + created_at + updated_at（不带删除字段）
- SoftDeleteModel：+ deleted_at（业务表，sync 墓碑）
- UserBaseModel：+ is_deleted（用户/auth 表，长期保留）
"""
import uuid
from datetime import datetime
from sqlalchemy import String, DateTime, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class BaseModel(Base):
    """所有表的根基类：只有 id + created_at + updated_at。"""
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
    """用户/auth 表基类：保留 is_deleted（auth 模块长期依赖）。"""
    __abstract__ = True
    is_deleted: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, index=True, comment="软删除标记：0正常 1已删除"
    )

    def to_dict(self) -> dict:
        """模型转字典（基础序列化，保留兼容）。"""
        result = {}
        for column in self.__table__.columns:
            value = getattr(self, column.name, None)
            if isinstance(value, datetime):
                value = value.isoformat()
            result[column.name] = value
        return result
```

> 注意：`to_dict` 原在 BaseModel，现在 auth/用户相关代码可能用它。放到 UserBaseModel（auth 表用）。业务表如果需要序列化走 Pydantic schema。若 `to_dict` 被业务表引用，编译会报错——届时在各业务 model 按需补。

- [ ] **Step 2: 验证 import 不报错**

Run: `cd backend && .venv/bin/python -c "from app.database.base import BaseModel, SoftDeleteModel, UserBaseModel; print('OK')"`
Expected: OK

- [ ] **Step 3: Commit**

```bash
git -C backend add app/database/base.py
git -C backend commit -m "refactor(phase-0a): BaseModel 拆三层（SoftDeleteModel/UserBaseModel）"
```

---

## Task 2: 业务模型改继承 SoftDeleteModel + 新字段

**Files:**
- Modify: `backend/app/models/ticket.py`（Ticket 改继承、status 改 String、加 images；其余 3 类先一起改，Task 5 再拆文件）

- [ ] **Step 1: 改 ticket.py 的 4 个业务模型**

把 `from app.database.base import BaseModel` 改为 `from app.database.base import SoftDeleteModel`，4 个类（Ticket/ReimbursementEntity/Trip/DuplicateBlacklist）的 `(BaseModel)` 改为 `(SoftDeleteModel)`。

Ticket 类额外改：
- `status` 字段：`Integer` → `String(50)`，default 改字符串：
```python
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, default="unreimbursed",
        comment="状态：unreimbursed/exported/reimbursed/voided/pendingReceipt/pendingConfirm/noReceipt",
    )
```
- 新增 `images` 字段（在 `image_paths` 后）：
```python
    from sqlalchemy import JSON
    images: Mapped[list | None] = mapped_column(JSON, nullable=True, comment="图片对象数组（ReceiptImage JSON）")
```
（实际把 `from sqlalchemy import ... JSON` 加到文件顶部 import）

Trip 类新增 `trip_type`：
```python
    trip_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="business", comment="出差类型"
    )
```

DuplicateBlacklist 新增 `entity_id`（`expires_at` 已存在，不动）：
```python
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="报销主体ID")
```

- [ ] **Step 2: 移除 4 个业务类里从旧 BaseModel 继承的 is_deleted**（新 SoftDeleteModel 没有 is_deleted，业务表不该再有）。原 ticket.py 的类没有显式声明 is_deleted（继承自旧 BaseModel），所以改继承后自动没有——确认无显式 is_deleted 声明即可。

- [ ] **Step 3: 验证 import**

Run: `cd backend && .venv/bin/python -c "from app.models.ticket import Ticket, Trip, ReimbursementEntity, DuplicateBlacklist; print('OK')"`
Expected: OK

- [ ] **Step 4: Commit**

```bash
git -C backend add app/models/ticket.py
git -C backend commit -m "refactor(phase-0a): 业务模型改继承 SoftDeleteModel + status字符串/images/trip_type/entity_id"
```

---

## Task 3: 用户模型改继承 UserBaseModel

**Files:**
- Modify: `backend/app/models/user.py`, `backend/app/models/sms_code.py`, `backend/app/models/user_settings.py`

- [ ] **Step 1: 3 个文件把 `import BaseModel` 改 `UserBaseModel`，类继承改 `(UserBaseModel)`**

每个文件：`from app.database.base import BaseModel` → `from app.database.base import UserBaseModel`；`class X(BaseModel)` → `class X(UserBaseModel)`。

- [ ] **Step 2: 移除这 3 个类里**显式声明的** is_deleted**（现在从 UserBaseModel 继承，避免重复）。如果原文件有 `is_deleted: Mapped[...]` 显式声明，删掉它（继承即可）。

- [ ] **Step 3: 验证 + 跑 smoke 测试确认 create_all 仍工作**

Run: `cd backend && .venv/bin/pytest tests/test_smoke.py -v`
Expected: 1 passed（说明 Base.metadata 能建全部表，继承链没断）

- [ ] **Step 4: Commit**

```bash
git -C backend add app/models/user.py app/models/sms_code.py app/models/user_settings.py
git -C backend commit -m "refactor(phase-0a): 用户/auth 模型改继承 UserBaseModel"
```

---

## Task 4: 模型拆分到独立文件

**Files:**
- Create: `backend/app/models/reimbursement_entity.py`, `trip.py`, `duplicate_blacklist.py`
- Modify: `backend/app/models/ticket.py`（只留 Ticket）
- Modify: `backend/app/models/__init__.py`（统一导出，向后兼容）

- [ ] **Step 1: 从 ticket.py 剪切 ReimbursementEntity 到 reimbursement_entity.py**

```python
# backend/app/models/reimbursement_entity.py
from sqlalchemy import String, Integer
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import SoftDeleteModel


class ReimbursementEntity(SoftDeleteModel):
    """报销主体表。"""
    __tablename__ = "reimbursement_entities"
    __table_args__ = ({"comment": "报销主体表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},)

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="主体名称")
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="主体类型")
    theme_color: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="主题色")
    is_default: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="是否默认：0否 1是")
```

- [ ] **Step 2: 同样剪切 Trip → trip.py，DuplicateBlacklist → duplicate_blacklist.py**（从 ticket.py 当前内容搬，含 Task 2 加的 trip_type / entity_id）

- [ ] **Step 3: ticket.py 只保留 Ticket 类**（删掉 ReimbursementEntity/Trip/DuplicateBlacklist 的定义）

- [ ] **Step 4: 更新 __init__.py 统一导出（保持旧的 `from app.models.ticket import ReimbursementEntity` 仍可用）**

```python
# backend/app/models/__init__.py
from app.models.user import User
from app.models.sms_code import SmsCode
from app.models.user_settings import UserSettings
from app.models.ticket import Ticket
from app.models.reimbursement_entity import ReimbursementEntity
from app.models.trip import Trip
from app.models.duplicate_blacklist import DuplicateBlacklist

# 向后兼容：旧的从 ticket 导入另外 3 个类的写法仍可用
import app.models.ticket as _ticket
_ticket.ReimbursementEntity = ReimbursementEntity
_ticket.Trip = Trip
_ticket.DuplicateBlacklist = DuplicateBlacklist

__all__ = ["User", "SmsCode", "UserSettings", "Ticket", "ReimbursementEntity", "Trip", "DuplicateBlacklist"]
```

- [ ] **Step 5: 验证所有导入路径都工作**

Run:
```bash
cd backend && .venv/bin/python -c "
from app.models import Ticket, Trip, ReimbursementEntity, DuplicateBlacklist, User
from app.models.ticket import Ticket as T2, ReimbursementEntity as R2  # 旧路径
print('OK', T2 is Ticket, R2 is ReimbursementEntity)
"
```
Expected: `OK True True`

- [ ] **Step 6: 更新 conftest.py 的 model import**（Task 0 Step 3 只导了 ticket，补上拆分后的）

把 conftest 的 `from app.models import ticket, user, sms_code, user_settings` 改为：
```python
from app.models import ticket, reimbursement_entity, trip, duplicate_blacklist, user, sms_code, user_settings  # noqa: F401
```

- [ ] **Step 7: 跑 smoke 测试**

Run: `cd backend && .venv/bin/pytest tests/test_smoke.py -v`
Expected: 1 passed

- [ ] **Step 8: Commit**

```bash
git -C backend add app/models/
git -C backend commit -m "refactor(phase-0a): 拆分 ticket.py 为 4 个独立 model 文件 + __init__ 统一导出"
```

---

## Task 5: 写迁移脚本 001_sync_fields.sql

**Files:**
- Create: `backend/scripts/migrations/001_sync_fields.sql`

> 此脚本给「已有旧库」用（init_db.sql 建的旧 schema）。新装环境由 Task 6 的 init_db.sql 直接建最新 schema。

- [ ] **Step 1: 写迁移脚本**（完整内容见 phase-0-spec.md §0a；含 tickets.status Integer→VARCHAR 回填 + 各表 is_deleted 先回填 deleted_at 再 DROP）

```sql
-- 阶段 0a 字段迁移：业务表加 deleted_at/trip_type/entity_id/images；tickets.status 改字符串存储
-- ⚠️ 顺序铁律：每张表必须「先回填 deleted_at（搬运 is_deleted=1 的行），再 DROP is_deleted」

-- 1. tickets
ALTER TABLE tickets ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE tickets ADD COLUMN images JSON NULL DEFAULT NULL COMMENT '图片对象数组（ReceiptImage JSON）';
CREATE INDEX idx_tickets_deleted_at ON tickets(deleted_at);
ALTER TABLE tickets ADD COLUMN status_new VARCHAR(50) NULL COMMENT '新状态（字符串）';
UPDATE tickets SET status_new = CASE status
    WHEN 0 THEN 'unreimbursed' WHEN 1 THEN 'exported' WHEN 2 THEN 'reimbursed'
    WHEN 3 THEN 'voided' WHEN 4 THEN 'pendingReceipt' WHEN 5 THEN 'pendingConfirm'
    WHEN 6 THEN 'noReceipt' ELSE 'unreimbursed' END;
UPDATE tickets SET status_new = 'unreimbursed' WHERE status_new IS NULL;  -- NULL 兜底
ALTER TABLE tickets DROP COLUMN status;
ALTER TABLE tickets CHANGE COLUMN status_new status VARCHAR(50) NOT NULL DEFAULT 'unreimbursed'
    COMMENT '状态：unreimbursed/exported/reimbursed/voided/pendingReceipt/pendingConfirm/noReceipt';
UPDATE tickets SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE tickets DROP COLUMN is_deleted;

-- 2. trips
ALTER TABLE trips ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE trips ADD COLUMN trip_type VARCHAR(50) NOT NULL DEFAULT 'business' COMMENT '出差类型' AFTER entity_id;
CREATE INDEX idx_trips_deleted_at ON trips(deleted_at);
UPDATE trips SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE trips DROP COLUMN is_deleted;

-- 3. reimbursement_entities
ALTER TABLE reimbursement_entities ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
CREATE INDEX idx_entities_deleted_at ON reimbursement_entities(deleted_at);
UPDATE reimbursement_entities SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE reimbursement_entities DROP COLUMN is_deleted;

-- 4. duplicate_blacklist（expires_at 已存在，不重复加）
ALTER TABLE duplicate_blacklist ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE duplicate_blacklist ADD COLUMN entity_id VARCHAR(36) NULL DEFAULT NULL COMMENT '报销主体ID' AFTER user_id;
CREATE INDEX idx_blacklist_deleted_at ON duplicate_blacklist(deleted_at);
CREATE INDEX idx_blacklist_entity_id ON duplicate_blacklist(entity_id);
UPDATE duplicate_blacklist SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE duplicate_blacklist DROP COLUMN is_deleted;
```

- [ ] **Step 2: Commit**

```bash
git -C backend add scripts/migrations/001_sync_fields.sql
git -C backend commit -m "feat(phase-0a): 字段迁移脚本 001_sync_fields.sql"
```

---

## Task 6: 更新 init_db.sql 为最新 schema

**Files:**
- Modify: `backend/scripts/init_db.sql`

- [ ] **Step 1: 把 init_db.sql 里 4 张业务表的 schema 改成最新**：
- 业务表去掉 `is_deleted` 列，加 `deleted_at DATETIME NULL`（+ 索引）
- tickets: `status VARCHAR(50) NOT NULL DEFAULT 'unreimbursed'`（不再 Integer）、加 `images JSON NULL`（保留 `image_paths TEXT`）
- trips: 加 `trip_type VARCHAR(50) NOT NULL DEFAULT 'business'`
- duplicate_blacklist: 加 `entity_id VARCHAR(36) NULL`（`expires_at` 本就有，确认在列）
- 用户表（users/sms_codes/user_settings）保留 `is_deleted`

> 参考当前 init_db.sql 结构逐表改。新装环境跑这个就是最新 schema，无需 migration。

- [ ] **Step 2: 在干净库上验证 init_db.sql 能跑通**

Run:
```bash
M=/opt/homebrew/opt/mysql/bin
$M/mysql -u root -pjjz2334556 -e "DROP DATABASE IF EXISTS dengdengxiaopiao;"
$M/mysql -u root -pjjz2334556 < backend/scripts/init_db.sql
$M/mysql -u root -pjjz2334556 dengdengxiaopiao -e "SHOW TABLES; DESCRIBE tickets;"
```
Expected: 7 表建成；tickets 表 status 列类型为 varchar，有 deleted_at/images，无 is_deleted

- [ ] **Step 3: 在干净库上验证 migration 脚本也能跑通**（模拟旧库→迁移）

migration 是给「已有老库」用的；验证需先有旧 schema 基线。关键时机：**在 Step 1 改 init_db.sql 之前**，先把当前（旧版）init_db.sql 存成基线。

```bash
M=/opt/homebrew/opt/mysql/bin
# 1) 拿「Task 6 改动前」的旧 init_db.sql 建基线库
$M/mysql -u root -pjjz2334556 -e "DROP DATABASE IF EXISTS ddxp_migtest; CREATE DATABASE ddxp_migtest"
$M/mysql -u root -pjjz2334556 ddxp_migtest < <(git -C backend show HEAD:scripts/init_db.sql)
# 2) 跑 migration
$M/mysql -u root -pjjz2334556 ddxp_migtest < backend/scripts/migrations/001_sync_fields.sql
# 3) 验证 + 清理
$M/mysql -u root -pjjz2334556 ddxp_migtest -e "DESCRIBE tickets;"
$M/mysql -u root -pjjz2334556 -e "DROP DATABASE ddxp_migtest"
```
Expected: tickets 表 `status` 列为 varchar、有 `deleted_at`/`images`、无 `is_deleted`（migration 成功）

> ⚠️ 若 Step 1 已提交、`HEAD:scripts/init_db.sql` 已是新 schema，用 `git log --oneline scripts/init_db.sql` 找迁移前的 commit 再 `git show <commit>:scripts/init_db.sql`。实在拿不到旧版（说明没有老库要迁），本步可跳过，并在 commit message 标注「migration 未对真实老库验证，首次生产部署需在备份后验证」。**不要对空库或已是新 schema 的库盲跑 migration**（必然报错，验证无效）。

- [ ] **Step 4: Commit**

```bash
git -C backend add scripts/init_db.sql
git -C backend commit -m "feat(phase-0a): init_db.sql 升级为最新 schema（deleted_at/status字符串/trip_type/entity_id/images）"
```

---

## Task 7: SQLAdmin 视图同步 column_list

**Files:**
- Modify: `backend/app/admin/views.py`

- [ ] **Step 1: 给 4 个业务 Admin 类的 column_list 加新字段**

- TicketAdmin: 在 column_list 加 `Ticket.deleted_at`、`Ticket.images`（status 已在）
- TripAdmin: 加 `Trip.trip_type`、`Trip.deleted_at`
- ReimbursementEntityAdmin: 加 `ReimbursementEntity.deleted_at`
- DuplicateBlacklistAdmin: 加 `DuplicateBlacklist.entity_id`、`DuplicateBlacklist.deleted_at`

> 各 Admin 类的 column_list 当前都不引用 is_deleted（已确认），故不会因字段删除报错。这里只是「让后台能看到新字段」。

- [ ] **Step 2: 验证 admin 模块 import 不报错**

Run: `cd backend && .venv/bin/python -c "from app.admin.views import *; print('OK')"`
Expected: OK

- [ ] **Step 3: Commit**

```bash
git -C backend add app/admin/views.py
git -C backend commit -m "feat(phase-0a): SQLAdmin 视图 column_list 同步新字段"
```

---

## Task 8: 全局 is_deleted 引用清理 + 0a 验收

- [ ] **Step 1: 搜索业务表残留的 is_deleted 引用**

Run: `cd backend && grep -rn "is_deleted" app/`
Expected: 仅命中 `user.py` / `sms_code.py` / `user_settings.py`（用户表，保留 is_deleted）和 `auth.py`（auth 模块）。
凡命中**业务表**（Ticket/Trip/ReimbursementEntity/DuplicateBlacklist）的 `.is_deleted` 引用，必须改为 `deleted_at` 逻辑或删除。
> ⚠️ 不要用 `grep -v "user"` 粗暴过滤——业务代码同行可能含 `user_id` 字样，会整行误漏。逐条人工判断。

- [ ] **Step 2: 跑全部测试 + 后端启动确认 0a 不破坏现有功能**

Run:
```bash
cd backend && .venv/bin/pytest tests/ -v
.venv/bin/uvicorn app.main:app --port 8000 &  # 启动确认不崩
sleep 3 && curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/docs
kill %1
```
Expected: 测试全过；/docs 返回 200

- [ ] **Step 3: 0a 验收 checklist**（对照 phase-0-spec.md §0a 验收逐条勾）

---

## Task 9: 0b 枚举映射（TDD）

**Files:**
- Create: `backend/app/utils/enum_mapping.py`
- Test: `backend/tests/test_enum_mapping.py`

- [ ] **Step 1: 写测试（先失败）**

```python
# backend/tests/test_enum_mapping.py
import pytest
from app.utils.enum_mapping import (
    VALID_TICKET_STATUSES, VALID_EXPENSE_CATEGORIES, VALID_ENTITY_TYPES, VALID_TRIP_TYPES,
    TICKET_STATUS_TRANSITIONS,
    validate_ticket_status, validate_expense_category, validate_entity_type, validate_trip_type,
    can_transition,
)


def test_ticket_statuses_align_ios():
    # 严格对齐 iOS Enums.swift：7 态
    assert VALID_TICKET_STATUSES == {"unreimbursed", "exported", "reimbursed", "voided",
                                     "pendingReceipt", "pendingConfirm", "noReceipt"}

def test_entity_types_align_ios():
    # iOS 只有 company/personal（无 project）
    assert VALID_ENTITY_TYPES == {"personal", "company"}

def test_trip_types_align_ios():
    # iOS 只有 business
    assert VALID_TRIP_TYPES == {"business"}

def test_validate_ticket_status_ok():
    assert validate_ticket_status("unreimbursed") == "unreimbursed"

def test_validate_ticket_status_wild():
    with pytest.raises(ValueError):
        validate_ticket_status("foo")

def test_validate_entity_type_none_ok():
    assert validate_entity_type(None) is None

def test_can_transition_legal_reimbursed_revoke():
    # FOUNDATION §2.2：已报销可撤回（非终态）
    assert can_transition("reimbursed", "unreimbursed") is True

def test_can_transition_illegal():
    assert can_transition("reimbursed", "exported") is False  # 已报销不能变已导出
    assert can_transition("pendingConfirm", "voided") is False  # 待确认不可作废
    assert can_transition("noReceipt", "voided") is False

def test_transitions_align_foundation():
    # 完整对照 FOUNDATION §2.2
    assert set(TICKET_STATUS_TRANSITIONS["unreimbursed"]) == {"exported", "reimbursed", "voided"}
    assert set(TICKET_STATUS_TRANSITIONS["voided"]) == {"unreimbursed"}
    assert set(TICKET_STATUS_TRANSITIONS["noReceipt"]) == {"unreimbursed", "pendingReceipt"}
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && .venv/bin/pytest tests/test_enum_mapping.py -v`
Expected: FAIL（module not found）

- [ ] **Step 3: 写实现**（完整内容见 phase-0-spec.md §0b）

```python
# backend/app/utils/enum_mapping.py
"""业务枚举常量与校验工具。所有枚举 DB 层统一存字符串（对齐 iOS rawValue）。"""
VALID_TICKET_STATUSES = frozenset({
    "unreimbursed", "exported", "reimbursed", "voided",
    "pendingReceipt", "pendingConfirm", "noReceipt",
})
VALID_EXPENSE_CATEGORIES = frozenset({"transport", "hotel", "dining", "office", "other"})
VALID_ENTITY_TYPES = frozenset({"personal", "company"})       # 对齐 iOS（无 project）
VALID_TRIP_TYPES = frozenset({"business"})                    # 对齐 iOS（仅 business）

# 状态转换白名单（字面对齐 Docs/FOUNDATION.md §2.2）
TICKET_STATUS_TRANSITIONS = {
    "unreimbursed": ["exported", "reimbursed", "voided"],
    "exported": ["reimbursed", "unreimbursed", "voided"],
    "reimbursed": ["unreimbursed", "voided"],
    "voided": ["unreimbursed"],
    "pendingReceipt": ["unreimbursed", "noReceipt", "voided"],
    "pendingConfirm": ["unreimbursed"],
    "noReceipt": ["unreimbursed", "pendingReceipt"],
}


def validate_ticket_status(value: str) -> str:
    if value not in VALID_TICKET_STATUSES:
        raise ValueError(f"未知 TicketStatus: {value}")
    return value

def validate_expense_category(value: str) -> str:
    if value not in VALID_EXPENSE_CATEGORIES:
        raise ValueError(f"未知 ExpenseCategory: {value}")
    return value

def validate_entity_type(value: str | None) -> str | None:
    if value is not None and value not in VALID_ENTITY_TYPES:
        raise ValueError(f"未知 EntityType: {value}")
    return value

def validate_trip_type(value: str) -> str:
    if value not in VALID_TRIP_TYPES:
        raise ValueError(f"未知 TripType: {value}")
    return value

def can_transition(from_status: str, to_status: str) -> bool:
    return to_status in TICKET_STATUS_TRANSITIONS.get(from_status, [])
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd backend && .venv/bin/pytest tests/test_enum_mapping.py -v`
Expected: 9 passed

- [ ] **Step 5: Commit**

```bash
git -C backend add app/utils/enum_mapping.py tests/test_enum_mapping.py
git -C backend commit -m "feat(phase-0b): 枚举校验集 + 状态转换白名单（对齐 iOS/FOUNDATION）"
```

---

## Task 10: 0c 响应规范（TDD）

**Files:**
- Modify: `backend/app/schemas/response.py`
- Modify: `backend/app/utils/response.py`
- Test: `backend/tests/test_response.py`

- [ ] **Step 1: 写测试**

```python
# backend/tests/test_response.py
from app.schemas.response import ResponseBase, PageResponse
from app.utils.response import success, error, success_page


def test_page_response_camelcase():
    d = PageResponse(items=[1, 2], total=2, page=1, page_size=20, total_pages=1).model_dump(by_alias=True)
    assert "pageSize" in d and "totalPages" in d  # camelCase
    assert "page_size" not in d

def test_success_has_data_key_even_when_none():
    d = success()  # 无数据
    assert "data" in d and d["data"] is None  # data 键恒在
    assert d["code"] == 200

def test_success_with_data():
    d = success({"k": "v"})
    assert d["data"] == {"k": "v"} and d["code"] == 200 and d["msg"] == "操作成功"

def test_error_http_code():
    d = error(404, "没找到")
    assert d["code"] == 404 and d["data"] is None

def test_success_page_keys():
    d = success_page([], 0, 1, 20, 0)
    assert set(d.keys()) >= {"items", "total", "page", "pageSize", "totalPages"}
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && .venv/bin/pytest tests/test_response.py -v`
Expected: FAIL（PageResponse 无 alias_generator / success 无 data 恒在）

- [ ] **Step 3: 改 schemas/response.py**

PageResponse 加 alias_generator（ResponseBase 保持）：
```python
from typing import Any
from pydantic import BaseModel, Field
from pydantic.alias_generators import to_camel

class ResponseBase(BaseModel):
    code: int = Field(default=200, description="状态码（=HTTP 状态码），200 成功")
    msg: str = Field(default="操作成功", description="提示信息")
    data: Any = Field(default=None, description="响应数据")

class PageResponse(BaseModel):
    """分页响应。字段 camelCase 对齐 iOS。"""
    model_config = {"alias_generator": to_camel, "populate_by_name": True}
    items: list[Any]
    total: int = 0
    page: int = 1
    page_size: int = Field(default=20, alias="pageSize")
    total_pages: int = Field(default=0, alias="totalPages")

class TokenData(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
```

- [ ] **Step 4: 改 utils/response.py**（去 exclude_none，data 恒在）

```python
# backend/app/utils/response.py
from typing import Any
from app.schemas.response import ResponseBase, PageResponse

def success(data: Any = None, msg: str = "操作成功") -> dict:
    """成功响应。code 恒为 200；data 永远输出（无数据为 null）。"""
    return ResponseBase(code=200, msg=msg, data=data).model_dump(by_alias=True)

def error(code: int, msg: str) -> dict:
    """错误响应。code 传 HTTP 状态码（401/404/409/422/500…），data 恒为 null。"""
    return ResponseBase(code=code, msg=msg, data=None).model_dump(by_alias=True)

def success_page(items: list, total: int, page: int, page_size: int, total_pages: int) -> dict:
    """分页响应辅助。五键恒齐。"""
    return PageResponse(items=items, total=total, page=page,
                        page_size=page_size, total_pages=total_pages).model_dump(by_alias=True)
```

- [ ] **Step 5: 跑测试 + 回归 auth 接口字段不变**

Run:
```bash
cd backend && .venv/bin/pytest tests/test_response.py -v
# 确认现有 auth 路由用的 success/error 仍兼容
.venv/bin/python -c "from app.utils.response import success, error; print(success({'a':1}), error(401,'x'))"
```
Expected: 测试通过；输出含 code/msg/data

- [ ] **Step 6: Commit**

```bash
git -C backend add app/schemas/response.py app/utils/response.py tests/test_response.py
git -C backend commit -m "feat(phase-0c): PageResponse camelCase + success/error/success_page（data 键恒在）"
```

---

## Task 11: 0d 通用工具 - paginate / filter_visible / require_user_id（TDD）

**Files:**
- Create: `backend/app/utils/query.py`
- Test: `backend/tests/test_query_utils.py`

- [ ] **Step 1: 写测试**

```python
# backend/tests/test_query_utils.py
import pytest
from sqlalchemy import select
from app.utils.query import paginate, filter_visible, require_user_id
from app.models.ticket import Ticket


async def test_paginate_basic(db):
    # 插 3 条
    db.add_all([Ticket(user_id="u1", entity_id="e1", amount=10) for _ in range(3)])
    await db.commit()
    items, total, page, page_size, total_pages = await paginate(db, select(Ticket), 1, 2)
    assert total == 3 and len(items) == 2 and total_pages == 2

async def test_paginate_invalid(db):
    with pytest.raises(ValueError):
        await paginate(db, select(Ticket), 0, 10)
    with pytest.raises(ValueError):
        await paginate(db, select(Ticket), 1, 200)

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
    class NoDel: pass
    # 用 select(1) 构造合法 stmt——不能用 select(NoDel)，后者会在进入函数前抛 ArgumentError（非 ValueError），pytest.raises 捕不到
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && .venv/bin/pytest tests/test_query_utils.py -v`
Expected: FAIL（module not found）

- [ ] **Step 3: 写实现 query.py**

```python
# backend/app/utils/query.py
"""查询工具：分页、用户归属、可见性过滤。"""
from sqlalchemy import Select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException


async def paginate(db, stmt, page: int = 1, page_size: int = 20):
    """分页。返回 (items, total, page, page_size, total_pages)。

    工具函数用普通默认值，不用 FastAPI Query()（Query 只在路由签名生效）。
    范围校验：路由层 Query(ge=1, le=100) 声明，这里再加一道防御。
    """
    if page < 1 or page_size < 1 or page_size > 100:
        raise ValueError("page >= 1 且 1 <= page_size <= 100")
    total = (await db.execute(Select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    offset = (page - 1) * page_size
    items = list((await db.execute(stmt.offset(offset).limit(page_size))).scalars().all())
    total_pages = (total + page_size - 1) // page_size
    return items, total, page, page_size, total_pages


def filter_visible(stmt, model_cls):
    """对 SoftDeleteModel 派生表过滤 deleted_at IS NULL。

    仅过滤单表墓碑；多表 JOIN 时调用方需对每个 SoftDeleteModel 分别调用。
    """
    if not hasattr(model_cls, "deleted_at"):
        raise ValueError(f"{model_cls.__name__} 没有 deleted_at 字段，不能调用 filter_visible")
    return stmt.where(model_cls.deleted_at.is_(None))


def require_user_id(current_user) -> str:
    """从依赖注入的 current_user 提取 user_id 并校验非空。"""
    if not current_user or not getattr(current_user, "id", None):
        raise HTTPException(status_code=401, detail="未登录")
    return str(current_user.id)
```

- [ ] **Step 4: 跑测试确认通过**

Run: `cd backend && .venv/bin/pytest tests/test_query_utils.py -v`
Expected: 7 passed

- [ ] **Step 5: Commit**

```bash
git -C backend add app/utils/query.py tests/test_query_utils.py
git -C backend commit -m "feat(phase-0d): 通用查询工具（paginate/filter_visible/require_user_id）"
```

---

## Task 12: 0d 查重工具（TDD）

**Files:**
- Create: `backend/app/services/duplicate.py`
- Test: `backend/tests/test_duplicate_query.py`

- [ ] **Step 1: 写测试**

```python
# backend/tests/test_duplicate_query.py
import pytest
from datetime import date, datetime, timezone
from decimal import Decimal
from app.models.ticket import Ticket
from app.models.duplicate_blacklist import DuplicateBlacklist
from app.services.duplicate import find_exact_duplicate, find_fuzzy_duplicates, find_blacklist_match


async def _mk(db, **kw):
    defaults = dict(user_id="u1", entity_id="e1", amount=Decimal("10.00"),
                    invoice_number="INV1", expense_date=datetime(2026, 1, 1), category="transport")
    defaults.update(kw)
    t = Ticket(**defaults)
    db.add(t)
    await db.commit()
    return t


# === 精确查重（跨主体）===
async def test_exact_duplicate_hit(db):
    await _mk(db, invoice_number="DUP")
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP")  # 不传 entity_id（跨主体）
    assert len(rows) == 1

async def test_exact_duplicate_cross_entity(db):
    """跨主体：同 invoice_number 在不同 entity 下仍应命中（FOUNDATION §五核心规则）。"""
    await _mk(db, entity_id="e1", invoice_number="DUP")
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP")
    assert len(rows) == 1  # 即使查询方属于别的主体，跨主体查询也命中

async def test_exact_duplicate_exclude_self(db):
    t = await _mk(db, invoice_number="DUP")
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP", exclude_id=t.id)
    assert rows == []

async def test_exact_duplicate_deleted_excluded(db):
    t = await _mk(db, invoice_number="DUP")
    t.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    rows = await find_exact_duplicate(db, Ticket, "u1", "DUP")
    assert rows == []


# === 疑似查重（跨主体，金额+日期+消费类型三要素）===
async def test_fuzzy_duplicate_hit(db):
    await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"), date(2026, 1, 1), "transport")
    assert len(rows) == 1

async def test_fuzzy_duplicate_category_mismatch(db):
    """消费类型不同 → 不命中（三要素之一不满足）。"""
    await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"), date(2026, 1, 1), "hotel")
    assert rows == []

async def test_fuzzy_duplicate_datetime_input(db):
    """传入 datetime 也能正确按日匹配（内部归一成 date，修 isoformat 带 T 的 bug）。"""
    await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1, 14, 30), category="dining")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"),
                                       datetime(2026, 1, 1, 9, 0), "dining")
    assert len(rows) == 1  # 同日不同时刻仍命中

async def test_fuzzy_duplicate_exclude_self(db):
    """exclude_id 排除自身（编辑票据时查重用）。"""
    t = await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"),
                                       date(2026, 1, 1), "transport", exclude_id=t.id)
    assert rows == []

async def test_fuzzy_duplicate_deleted_excluded(db):
    """已软删的票据不参与疑似查重。"""
    t = await _mk(db, amount=Decimal("99.00"), expense_date=datetime(2026, 1, 1), category="transport")
    t.deleted_at = datetime.now(timezone.utc)
    await db.commit()
    rows = await find_fuzzy_duplicates(db, Ticket, "u1", Decimal("99.00"), date(2026, 1, 1), "transport")
    assert rows == []


# === 黑名单查重 ===
async def test_blacklist_not_expired(db):
    db.add(DuplicateBlacklist(user_id="u1", invoice_number="BL1", expires_at=datetime(2099, 1, 1)))
    await db.commit()
    rows = await find_blacklist_match(db, DuplicateBlacklist, "u1", "BL1")
    assert len(rows) == 1

async def test_blacklist_null_expires_never_expires(db):
    db.add(DuplicateBlacklist(user_id="u1", invoice_number="BL2", expires_at=None))
    await db.commit()
    rows = await find_blacklist_match(db, DuplicateBlacklist, "u1", "BL2")
    assert len(rows) == 1  # NULL 视为永不过期
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && .venv/bin/pytest tests/test_duplicate_query.py -v`
Expected: FAIL（module not found）

- [ ] **Step 3: 写实现 duplicate.py**（完整代码见 phase-0-spec.md §0d；注意 import func、用 now(timezone.utc)、func.date 跨库用 isoformat）

```python
# backend/app/services/duplicate.py
"""查重基础查询工具。

FOUNDATION §五 查重规则（核心契约）：
- 精确查重：**跨报销主体**，同发票号 → 直接拦截
- 疑似查重：**跨主体**，金额 + 开票日期 + 消费类型 三要素（不含发票号）
- 黑名单：发票号在有效期内
"""
from sqlalchemy import Select, func
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal
from datetime import date, datetime, timezone


async def find_exact_duplicate(db, Ticket_cls, user_id, invoice_number, exclude_id=None):
    """精确查重（**跨报销主体**）：同用户 + 同发票号 + 未删除。

    FOUNDATION §五：同一发票号在任意主体下只允许一次 → **不按 entity_id 过滤**。
    """
    stmt = Select(Ticket_cls).where(
        Ticket_cls.user_id == user_id,
        Ticket_cls.invoice_number == invoice_number,
        Ticket_cls.deleted_at.is_(None),
    )
    if exclude_id:
        stmt = stmt.where(Ticket_cls.id != exclude_id)
    return list((await db.execute(stmt)).scalars().all())


async def find_fuzzy_duplicates(db, Ticket_cls, user_id, amount, expense_date, category, exclude_id=None):
    """疑似查重（**跨主体**）：同用户 + 同金额 + 同日期 + 同消费类型 + 未删除。

    FOUNDATION §五：金额 + 开票日期 + 消费类型三要素（不含发票号、跨主体）。
    expense_date 若传 datetime 先归一成 date，isoformat 后与 func.date() 比较
    （修 `2026-01-01T00:00:00` vs SQL `DATE()`=`2026-01-01` 不匹配的 bug）。
    """
    if isinstance(expense_date, datetime):
        expense_date = expense_date.date()
    stmt = Select(Ticket_cls).where(
        Ticket_cls.user_id == user_id,
        Ticket_cls.amount == amount,
        func.date(Ticket_cls.expense_date) == expense_date.isoformat(),
        Ticket_cls.category == category,
        Ticket_cls.deleted_at.is_(None),
    )
    if exclude_id:
        stmt = stmt.where(Ticket_cls.id != exclude_id)
    return list((await db.execute(stmt)).scalars().all())


async def find_blacklist_match(db, Blacklist_cls, user_id, invoice_number):
    """黑名单查重：发票号在有效期内（expires_at NULL 视为永不过期）。"""
    now = datetime.now(timezone.utc)
    stmt = Select(Blacklist_cls).where(
        Blacklist_cls.user_id == user_id,
        Blacklist_cls.invoice_number == invoice_number,
        Blacklist_cls.deleted_at.is_(None),
        (Blacklist_cls.expires_at > now) | (Blacklist_cls.expires_at.is_(None)),
    )
    return list((await db.execute(stmt)).scalars().all())
```

> 注：SQLite 不支持时区 aware datetime 与 naive 比较。测试里 `expires_at=datetime(2099,1,1)`（naive）、实现用 `now(timezone.utc)`（aware），比较时 SQLite 可能类型不匹配。实现 Task 时若 test_blacklist_not_expired 失败，把 `now` 改为 `datetime.utcnow()`（naive）以兼容 SQLite 单测，并在注释标注 MySQL 生产用 aware。

- [ ] **Step 4: 跑测试确认通过**

Run: `cd backend && .venv/bin/pytest tests/test_duplicate_query.py -v`
Expected: 11 passed

- [ ] **Step 5: Commit**

```bash
git -C backend add app/services/duplicate.py tests/test_duplicate_query.py
git -C backend commit -m "feat(phase-0d): 查重工具（exact/fuzzy/blacklist）"
```

---

## Task 13: 0e 契约冻结文档

**Files:**
- Create: `backend/docs/plans/phase-0-contract.md`

- [ ] **Step 1: 撰写 phase-0-contract.md**（11 节，300-500 行；内容大纲见 phase-0-spec.md §0e）

必含：API 路径（Auth/Entity/Ticket/Trip/File/Settings/Sync）、数据格式约定（从施工图纸 §十二 摘录填充，**不可留占位符**）、响应格式（code=HTTP、data 恒在）、枚举常量（4 类，DB 存字符串，对齐 iOS）、错误码 HTTP 对照表、deleted_at 语义、用户归属过滤、ID 策略、金额传输、Service 最小协议、AI 施工禁区（完整 14 条）。

- [ ] **Step 2: 自查契约文档**——引用的字段名/路径与 phase-0-spec.md、施工图纸.md、iOS DTO 一致；无 `[占位符]`。

- [ ] **Step 3: Commit**

```bash
git -C backend add docs/plans/phase-0-contract.md
git -C backend commit -m "docs(phase-0e): 阶段 1 施工契约（冻结）"
```

---

## Task 14: 阶段 0 总验收

- [ ] **Step 1: 全量测试**

Run: `cd backend && .venv/bin/pytest tests/ -v`
Expected: 全绿（smoke + enum + response + query + duplicate）

- [ ] **Step 2: 对照 phase-0-spec.md §六 验收逐条勾**（0a-0e 各项 + auth 回归 + 5 commit）

- [ ] **Step 3: 确认阶段 1 启动条件就绪**：6 个业务模块可并行开发（地基齐全、契约冻结）

---

## Self-Review（计划作者自检）

**Spec 覆盖：**
- 0a 字段迁移 → Task 1-8 ✓（三层基类/模型/迁移/init/SQLAdmin/清理/验收）
- 0b 枚举 → Task 9 ✓
- 0c 响应 → Task 10 ✓
- 0d 工具 → Task 11-12 ✓（含测试基建已前置到 Task 0）
- 0e 契约 → Task 13 ✓
- 三个用户决策（全存单词/code=HTTP/data恒在）→ Task 9/10 体现 ✓
- reviewer 13 条反馈（测试基建前置/paginate Query bug/白名单对齐 FOUNDATION/NULL兜底/func.date兼容 等）→ 均在对应 Task 落实 ✓

**风险点（执行时注意）：**
1. SQLite 时区 aware datetime vs naive（Task 12 黑名单测试可能踩）——已在 Task 12 Step 3 注释标注 fallback。
2. func.date 跨库——已用 isoformat() + datetime 归一成 date。
3. to_dict 从 BaseModel 移到 UserBaseModel——若 auth 代码依赖业务表的 to_dict，Task 1 Step 2 需补。
4. migration 验证依赖旧 schema 基线——Task 6 Step 3 已说明拿不到旧版时如何处理（不可用 git HEAD~5 盲跑、不对空库/新库盲跑）。
5. **DB nullable vs FOUNDATION 必填语义**：现有 model 里 `Ticket.entity_id`、`Trip.destination` 等是 nullable，但 FOUNDATION §3 要求必填。本阶段不改字段约束（零迁移风险），约定为「DB 宽松、Pydantic schema 严格校验」。**0e 契约（Task 13）必须写明这一条**，避免阶段 1 实现分叉。
6. **查重跨主体是核心契约**（本轮 reviewer 修正）：`find_exact_duplicate` / `find_fuzzy_duplicates` 都**不按 entity_id 过滤**（FOUNDATION §五「同一发票号在任意主体下只允许一次」）。阶段 1 ticket 模块的 `POST /tickets` 必须用跨主体查重，不可加 entity_id 限定。
