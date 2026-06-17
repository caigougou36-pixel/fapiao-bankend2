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
| `tickets` | 加 `deleted_at: DateTime NULL`；移除 `is_deleted`；加 `images: JSON NULL`（保留 `image_paths: Text`）；**`status`: `Integer → VARCHAR(20)`（枚举统一存字符串，见 0b）** |
| `trips` | 加 `deleted_at: DateTime NULL`；加 `trip_type: VARCHAR(50) DEFAULT 'business'`；移除 `is_deleted` |
| `reimbursement_entities` | 加 `deleted_at: DateTime NULL`；移除 `is_deleted` |
| `duplicate_blacklist` | 加 `deleted_at: DateTime NULL`；加 `entity_id: VARCHAR(36) NULL + INDEX idx_entity_id`；移除 `is_deleted`（注：`expires_at` 已存在于 model `ticket.py:89`，无需迁移，仅需确认 `init_db.sql` 同步） |

**用户相关表（3 张）：保留 `is_deleted`**

| 表 | 改动 |
|---|---|
| `users` | 无改动（保留 `is_deleted`）|
| `sms_codes` | 无改动 |
| `user_settings` | 无改动 |

**理由：** `Docs/施工图纸.md §十三 禁区第 7 条` 字面要求"同步业务查询统一以 `deleted_at` 为准"，只约束业务表查询；用户/auth 表不参与同步业务，且 auth 模块（19 项安全修复）已依赖 `is_deleted`，不动避免破坏。

**关于 `duplicate_blacklist` 同时有 `deleted_at` 和 `expires_at`（非重复）：** 语义不同——`expires_at` = 自然过期（1 年后失效）；`deleted_at` = sync 墓碑（黑名单在 sync 范围内，主动删除走墓碑同步到其他设备）。两个机制各管一摊。

**BaseModel 三层拆分方案：**

现状：`app/database/base.py` 的 `BaseModel` 把 `is_deleted` 作为通用字段继承给所有表（见 `base.py:46-52`）。业务表要改用 `deleted_at`，但直接从 `BaseModel` 移除 `is_deleted` 会破坏 auth 相关表（禁区第 11 条）。因此拆成一个根基类 + 两个特化子类：

```python
# app/database/base.py
class BaseModel(Base):
    """所有表的根基类：只有 id + created_at + updated_at（不带任何删除字段）"""
    __abstract__ = True
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

class SoftDeleteModel(BaseModel):
    """业务表基类：加 deleted_at（软删除墓碑时间戳，sync 用）"""
    __abstract__ = True
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

class UserBaseModel(BaseModel):
    """用户/auth 表基类：保留 is_deleted（auth 模块长期依赖，非临时货）"""
    __abstract__ = True
    is_deleted: Mapped[int] = mapped_column(Integer, default=0, index=True)
```

**继承分配：**

| 表 | 继承 | 说明 |
|---|---|---|
| tickets / trips / reimbursement_entities / duplicate_blacklist | `SoftDeleteModel` | 业务表，统一 `deleted_at` 可见性 |
| users / sms_codes / user_settings | `UserBaseModel` | 用户/auth 表，保留 `is_deleted`（user_settings 沿用现状，零迁移） |

> 命名说明：原草案的 `LegacySoftDeleteModel` 改名 `UserBaseModel`——"Legacy"会误导成"待淘汰的临时货"，但 auth 模块会长期依赖它，命名应反映长期性。

#### 数据库迁移脚本

**新建 `backend/scripts/migrations/001_sync_fields.sql`：**

```sql
-- 阶段 0a 字段迁移：业务表加 deleted_at / trip_type / entity_id / images；tickets.status 改字符串存储
-- ⚠️ 顺序铁律：每张表必须「先回填 deleted_at（把 is_deleted=1 的软删数据搬过去），再 DROP is_deleted」，
--    否则软删墓碑永久丢失，破坏 sync 删除语义。
-- ⚠️ duplicate_blacklist.expires_at 已存在于 model（ticket.py:89），本脚本不重复添加；
--    若目标库由极旧版 init_db.sql 建成、缺该列，需先单独执行
--    ALTER TABLE duplicate_blacklist ADD COLUMN expires_at DATETIME NULL COMMENT '过期时间（默认1年）';

-- 1. tickets 表
ALTER TABLE tickets ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE tickets ADD COLUMN images JSON NULL DEFAULT NULL COMMENT '图片对象数组（ReceiptImage JSON）';
CREATE INDEX idx_tickets_deleted_at ON tickets(deleted_at);
-- 1a. tickets.status: Integer → VARCHAR(20)（枚举统一存字符串，见 0b 决策）
ALTER TABLE tickets ADD COLUMN status_new VARCHAR(20) NULL COMMENT '新状态（字符串）';
UPDATE tickets SET status_new = CASE status
    WHEN 0 THEN 'unreimbursed'
    WHEN 1 THEN 'exported'
    WHEN 2 THEN 'reimbursed'
    WHEN 3 THEN 'voided'
    WHEN 4 THEN 'pendingReceipt'
    WHEN 5 THEN 'pendingConfirm'
    WHEN 6 THEN 'noReceipt'
    ELSE 'unreimbursed'
END;
-- NULL 兜底：SQL 三值逻辑下 CASE NULL 不走 ELSE 分支，status 若意外为 NULL 则 status_new 仍为 NULL
UPDATE tickets SET status_new = 'unreimbursed' WHERE status_new IS NULL;
ALTER TABLE tickets DROP COLUMN status;
ALTER TABLE tickets CHANGE COLUMN status_new status VARCHAR(20) NOT NULL DEFAULT 'unreimbursed' COMMENT '状态：unreimbursed/exported/reimbursed/voided/pendingReceipt/pendingConfirm/noReceipt';
-- 1b. 回填软删墓碑，再删 is_deleted
UPDATE tickets SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE tickets DROP COLUMN is_deleted;

-- 2. trips 表
ALTER TABLE trips ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE trips ADD COLUMN trip_type VARCHAR(50) DEFAULT 'business' COMMENT '出差类型' AFTER entity_id;
CREATE INDEX idx_trips_deleted_at ON trips(deleted_at);
UPDATE trips SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE trips DROP COLUMN is_deleted;

-- 3. reimbursement_entities 表
ALTER TABLE reimbursement_entities ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
CREATE INDEX idx_entities_deleted_at ON reimbursement_entities(deleted_at);
UPDATE reimbursement_entities SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE reimbursement_entities DROP COLUMN is_deleted;

-- 4. duplicate_blacklist 表
ALTER TABLE duplicate_blacklist ADD COLUMN deleted_at DATETIME NULL DEFAULT NULL COMMENT '软删除时间戳';
ALTER TABLE duplicate_blacklist ADD COLUMN entity_id VARCHAR(36) NULL DEFAULT NULL COMMENT '报销主体ID' AFTER user_id;
CREATE INDEX idx_blacklist_deleted_at ON duplicate_blacklist(deleted_at);
CREATE INDEX idx_blacklist_entity_id ON duplicate_blacklist(entity_id);
UPDATE duplicate_blacklist SET deleted_at = NOW() WHERE is_deleted = 1 AND deleted_at IS NULL;
ALTER TABLE duplicate_blacklist DROP COLUMN is_deleted;
```

**同步更新 `backend/scripts/init_db.sql`：** 让新装环境直接建最新 schema（含 `deleted_at` / `trip_type` / `entity_id` / `images`），无 `is_deleted` 字段（业务表）。

**`images` 字段语义（0a 只建字段，读写规则在阶段 1 ticket 模块落地）：**
- **JSON schema** 对齐 iOS `ReceiptImage`（见 `施工图纸.md §九`）：`{id, remoteURL?, sha256?, uploadStatus, createdAt}`。`localPath` 是前端本地字段，后端不存。
- **写策略**：阶段 1 ticket CRUD 写 `images`；`image_paths` 冻结为 legacy 只读（保留兼容）。
- **读策略**：迁移期双读——优先 `images`，为空 fallback `image_paths`（见 `施工图纸.md §四 后端图片字段`）。

#### 文件清单

- 新建：`backend/tests/conftest.py` + `backend/pyproject.toml`（pytest 基建，**0a 第一步必须先建**——0a/0b/0c 验收都依赖测试能跑；详见「执行顺序」）
- 修改：`backend/app/database/base.py`（拆 BaseModel / SoftDeleteModel / UserBaseModel 三层）
- 修改：`backend/app/models/ticket.py`（Ticket 改继承 SoftDeleteModel；`status` 字段 `Integer → String(20)`；加 `images` 字段）
- 修改：`backend/app/models/ticket.py`（ReimbursementEntity / Trip / DuplicateBlacklist 改继承 SoftDeleteModel，加对应字段）—— **或拆分到独立文件**（参考下文「模型拆分决策」）
- 修改：`backend/app/models/user.py`（User 改继承 UserBaseModel）
- 修改：`backend/app/models/sms_code.py`（SmsCode 改继承 UserBaseModel）
- 修改：`backend/app/models/user_settings.py`（UserSettings 改继承 **UserBaseModel**——沿用现状 is_deleted，零迁移）
- 核对 SQLAdmin 视图：[views.py](backend/app/admin/views.py) 4 个 Admin 类均为显式 `column_list`，**均未引用 `is_deleted`**，故 0a 改完不会报错；**必做**：把 `deleted_at` / `trip_type` / `entity_id` / `images` 加进对应 `column_list`，否则阶段 1 用 SQLAdmin 调试时看不到新字段
- 全局清理：`grep -rn "is_deleted" backend/app/`，确认业务表相关引用已清除（auth / user 表的引用保留）
- 新建：`backend/scripts/migrations/001_sync_fields.sql`
- 修改：`backend/scripts/init_db.sql`（新装环境建最新 schema：含 `deleted_at` / `trip_type` / `entity_id` / `images` / `status(字符串)`，业务表无 `is_deleted`，**并确认 `duplicate_blacklist.expires_at` 在列**）

**模型拆分决策（必须做）：** 当前 `app/models/ticket.py` 一个文件挤了 4 个类（Ticket/ReimbursementEntity/Trip/DuplicateBlacklist），阶段 1 各业务模块要独立维护自己的 model，必须拆分为 4 个独立文件：
- 保留 `app/models/ticket.py`（只含 Ticket）
- 新建 `app/models/reimbursement_entity.py`
- 新建 `app/models/trip.py`
- 新建 `app/models/duplicate_blacklist.py`
- 修改 `app/models/__init__.py` 统一导出，保持现有 `from app.models.ticket import ReimbursementEntity` 等导入路径仍可工作（向后兼容）

**理由：** 阶段 1 是 6 路并行，每个 subagent 负责一个模块，必须能独立修改自己的 model 文件，避免 4 个 subagent 同时改 `ticket.py` 引起 merge conflict。

#### 验收

- `pytest tests/` 通过（含新增的模型字段测试；**前提：测试基建 conftest.py 已在 0a 第一步建好**）
- 起 MySQL：`docker-compose up -d mysql`（端口见 `docker-compose.yml`），再 `mysql -u root -p < scripts/init_db.sql` 在新实例成功建库，且 `duplicate_blacklist` 含 `expires_at` 列
- `mysql -u root -p existing_db < scripts/migrations/001_sync_fields.sql` 在已有数据库成功迁移
- **墓碑回填验证**：迁移前若有 `is_deleted=1` 的行，迁移后这些行 `deleted_at` 非空（墓碑已搬），且 `is_deleted` 列已不存在
- **status 验证**：`tickets.status` 列类型为 VARCHAR(20)，旧数字值已正确转成对应字符串（0→unreimbursed …）
- SQLAdmin 后台 4 张业务表显示新字段（无 `is_deleted` 幽灵列）
- `grep -rn "is_deleted" backend/app/` 仅命中 auth / user 相关代码，业务表无残留引用
- `app/database/base.py` 三层基类（BaseModel / SoftDeleteModel / UserBaseModel）清晰，无重复字段

---

### 工作项 0b：枚举映射工具

**目标：** 集中管理业务枚举常量，提供 int ↔ 字符串映射，与 iOS `TicketStatus.rawValue` / `ExpenseCategory.rawValue` 对齐。

**位置：** `backend/app/utils/enum_mapping.py`（按施工排期表 §0b 要求，**不放 `schemas/`**，因为这是工具不是 Pydantic schema）

#### 设计

```python
# app/utils/enum_mapping.py
"""业务枚举常量与校验工具。
对齐 Docs/FOUNDATION.md §2.1 (TicketStatus) / §3.4 (ExpenseCategory) /
§4 (EntityType) / §5 (TripType)，以及 iOS Swift enum rawValue。

决策（见 0a/0b）：所有枚举 DB 层统一存字符串（与 iOS rawValue 一致），
不再做 int 映射，省去翻译层。本模块只提供合法值校验集 + 状态转换白名单。
"""

# === TicketStatus（FOUNDATION §2.1，7 态）===
VALID_TICKET_STATUSES = frozenset({
    "unreimbursed",    # 未报销
    "exported",        # 已导出
    "reimbursed",      # 已报销
    "voided",          # 已作废
    "pendingReceipt",  # 待补票
    "pendingConfirm",  # 待确认
    "noReceipt",       # 无票
})

# === ExpenseCategory（FOUNDATION §3.4，5 类）===
VALID_EXPENSE_CATEGORIES = frozenset({
    "transport",  # 交通
    "hotel",      # 住宿
    "dining",     # 餐饮
    "office",     # 办公
    "other",      # 其他
})

# === EntityType（FOUNDATION §4；严格对齐 iOS Enums.swift，当前 2 类）===
VALID_ENTITY_TYPES = frozenset({
    "personal",  # 个人
    "company",   # 公司
})

# === TripType（FOUNDATION §5；严格对齐 iOS Enums.swift，当前 1 类）===
VALID_TRIP_TYPES = frozenset({
    "business",  # 出差
})

# === 状态转换白名单（FOUNDATION §2.2）===
# key = from_status, value = 允许的 to_status 列表
TICKET_STATUS_TRANSITIONS = {
    # 字面对齐 Docs/FOUNDATION.md §2.2。注意 reimbursed/voided 不是终态：
    # 已报销可撤回、已作废可撤销（均回未报销）。
    "unreimbursed": ["exported", "reimbursed", "voided"],       # 导出 / 直报 / 作废
    "exported": ["reimbursed", "unreimbursed", "voided"],       # 确认报销 / 撤回 / 作废
    "reimbursed": ["unreimbursed", "voided"],                   # 撤回 / 作废（非终态）
    "voided": ["unreimbursed"],                                 # 撤销作废（非终态）
    "pendingReceipt": ["unreimbursed", "noReceipt", "voided"],  # 上传发票 / 取消补票 / 作废
    "pendingConfirm": ["unreimbursed"],                         # 确认完成（不可作废）
    "noReceipt": ["unreimbursed", "pendingReceipt"],            # 补发票 / 标记待补票
}


def validate_ticket_status(value: str) -> str:
    """校验 TicketStatus 合法性。未知值抛 ValueError，供 service 转 HTTPException(422)。"""
    if value not in VALID_TICKET_STATUSES:
        raise ValueError(f"未知 TicketStatus: {value}")
    return value


def validate_expense_category(value: str) -> str:
    """校验 ExpenseCategory 合法性。"""
    if value not in VALID_EXPENSE_CATEGORIES:
        raise ValueError(f"未知 ExpenseCategory: {value}")
    return value


def validate_entity_type(value: str | None) -> str | None:
    """校验 EntityType 合法性（允许 None）。"""
    if value is not None and value not in VALID_ENTITY_TYPES:
        raise ValueError(f"未知 EntityType: {value}")
    return value


def validate_trip_type(value: str) -> str:
    """校验 TripType 合法性。"""
    if value not in VALID_TRIP_TYPES:
        raise ValueError(f"未知 TripType: {value}")
    return value


def can_transition(from_status: str, to_status: str) -> bool:
    """检查 TicketStatus 状态转换是否合法（依据 FOUNDATION §2.2 白名单）。"""
    allowed = TICKET_STATUS_TRANSITIONS.get(from_status, [])
    return to_status in allowed
```

**关键决策：**

- **枚举统一存字符串（不再 int 映射）：** API 层和 DB 层都用字符串（与 iOS rawValue 一致），省去翻译层，少一类 bug。原草案的 `*_TO_INT` / `int_to_*` 全部删除。
- **本模块只做两件事：** ① 合法值校验集（`VALID_*`，防野值写入）② TicketStatus 状态转换白名单（`can_transition`）。
- **白名单独立：** `TICKET_STATUS_TRANSITIONS` 单独定义，不与校验集耦合。
- **未知值处理：** 校验函数抛 `ValueError`，由 service 层转 `HTTPException(422)`。
- **Trip 状态转换不在本模块：** Trip 的 `tripStatus` 是 iOS 端计算属性，后端 Trip 表无状态列；其转换规则留待阶段 1 trip 模块按业务定。

#### 测试覆盖

- `validate_ticket_status`：7 个合法值通过 + 至少 2 个野值（如 `"foo"`、`""`）抛 ValueError
- `validate_expense_category`：5 个合法值 + 野值
- `validate_entity_type`：2 个合法值（personal/company）+ `None` 通过 + 野值（如 project）抛错
- `validate_trip_type`：1 个合法值（business）+ 野值（如 training）抛错
- `can_transition`：覆盖白名单允许的所有合法路径（含撤回 `reimbursed → unreimbursed`、撤销作废 `voided → unreimbursed`）+ 至少 3 条非法路径（如 `reimbursed → exported`、`pendingConfirm → voided`、`noReceipt → voided`）

#### 文件清单

- 新建：`backend/app/utils/enum_mapping.py`
- 新建：`backend/tests/test_enum_mapping.py`

#### 验收

- 单测覆盖所有校验集（合法 + 野值）+ 状态转换白名单（合法 + 非法路径）
- `pytest tests/test_enum_mapping.py` 通过
- `can_transition("reimbursed", "exported") == False`（非法路径守护；而 `can_transition("reimbursed", "unreimbursed") == True`——已报销可撤回，非终态）
- `validate_ticket_status("foo")` 抛 ValueError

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
from typing import Any
from app.schemas.response import ResponseBase, PageResponse

def success(data: Any = None, msg: str = "操作成功") -> dict:
    """成功响应。code 恒为 200；data 永远输出（无数据时为 null），响应体恒为 {code, msg, data}，
    让 iPhone 端无需判断 data 键是否存在。"""
    return ResponseBase(code=200, msg=msg, data=data).model_dump(by_alias=True)

def error(code: int, msg: str) -> dict:
    """错误响应。code 传 HTTP 状态码（401/403/404/409/422/500…），data 恒为 null。"""
    return ResponseBase(code=code, msg=msg, data=None).model_dump(by_alias=True)

def success_page(items: list, total: int, page: int, page_size: int, total_pages: int) -> dict:
    """分页响应辅助。五键恒齐：items/total/page/pageSize/totalPages。"""
    return PageResponse(items=items, total=total, page=page,
                        page_size=page_size, total_pages=total_pages
                        ).model_dump(by_alias=True)
```

#### 测试覆盖

- `ResponseBase(code=200, msg="OK", data={"k": "v"}).model_dump(by_alias=True)` 输出 `{code, msg, data}`
- `PageResponse(items=[1,2,3], total=3, page=1, page_size=20, total_pages=1).model_dump(by_alias=True)` 输出含 `pageSize` / `totalPages`（camelCase）
- `success({"k": "v"})` 返回 dict 含 `code/msg/data` 三键
- `success()` 无数据时返回 `{"code":200,"msg":"操作成功","data":null}`（data 键恒在，值为 null）
- `success_page([], 0, 1, 20, 0)` 返回 dict 含 `items/total/page/pageSize/totalPages` 五键（camelCase）

#### 文件清单

- 修改：`backend/app/schemas/response.py`（PageResponse 加 alias_generator）
- 修改：`backend/app/utils/response.py`（success/error 走 Pydantic 校验，新增 success_page）
- 新建：`backend/tests/test_response.py`

#### 验收

- 现有 5 个 auth 接口返回的 JSON 字段不变（仍为 `{code, msg, data}`）
- 成功但无数据的响应恒含 `"data": null`（data 键永远在）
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
from fastapi import HTTPException

async def paginate(
    db: AsyncSession,
    stmt: Select,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list, int, int, int, int]:
    """分页查询。返回 (items, total, page, page_size, total_pages)，共 5 个值。

    注意：工具函数用普通默认值，**不用 FastAPI 的 Query()**——Query 只在路由签名里生效，
    直接调用 paginate() 会拿到 Query 对象而非数字。范围校验由路由层 Query(ge=1, le=100) 声明，
    这里再加一道防御。
    """
    if page < 1 or page_size < 1 or page_size > 100:
        raise ValueError("page >= 1 且 1 <= page_size <= 100")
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
    """对 SoftDeleteModel 派生表过滤 deleted_at IS NULL。

    仅过滤单表墓碑；多表 JOIN 时调用方需对每个 SoftDeleteModel 分别调用，否则未过滤表的墓碑会泄漏。
    """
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
from sqlalchemy import Select, func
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
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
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
- **`func.date(expense_date)` 跨库差异（已知坑）：** MySQL `DATE()` 返回 date 类型、SQLite 返回字符串 `'YYYY-MM-DD'`；测试用 aiosqlite、生产用 MySQL，行为可能不同。实现时统一用 `expense_date.isoformat()` 比较，或为 SQLite 单测单独处理。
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
- （测试基建 conftest.py / pyproject.toml 已在 **0a 第一步**建好，本工作项不重复）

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

> ⚠️ 占位符——**0e implementer 必须从 `Docs/施工图纸.md §十二` 摘录完整表格填充**（日期时间 / 金额 / 枚举 / 空值 / JSON 命名 / 分页 / 认证 / ID），不可留空交付。

## 3. 响应格式（摘自 0c）

- ResponseBase: {code, msg, data}，code = HTTP 状态码；data 键恒在（无数据时为 null）
- PageResponse: {items, total, page, pageSize, totalPages}
- 字段 camelCase

## 4. 枚举常量（摘自 0b）

**存储决策：所有枚举 DB 层统一存字符串（与 iOS rawValue 一致），不做 int 映射。**

- TicketStatus（7 态）：`unreimbursed` / `exported` / `reimbursed` / `voided` / `pendingReceipt` / `pendingConfirm` / `noReceipt`
- ExpenseCategory（5 类）：`transport` / `hotel` / `dining` / `office` / `other`
- EntityType（2 类，对齐 iOS）：`personal` / `company`
- TripType（1 类，对齐 iOS）：`business`
- 状态转换白名单与校验函数见 `app/utils/enum_mapping.py`（`VALID_*` 校验集 + `can_transition`）

## 5. 错误码映射（code = HTTP 状态码）

响应体 `code` 字段语义 = HTTP 状态码（成功 200，不另设业务码）。常用映射：

| 场景 | HTTP / code | 说明 |
|---|---|---|
| 成功 | 200 | 正常返回 |
| 参数校验失败 | 422 | Pydantic 校验 / 枚举野值 |
| 未登录 / token 失效 | 401 | 需重新登录或刷新 token |
| 无权限 | 403 | 资源不属于当前用户 |
| 资源不存在 | 404 |  |
| 业务冲突 | 409 | 如票据号重复、主体不可删 |
| 服务器错误 | 500 |  |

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

## 11. AI 施工禁区（完整 14 条）

前 9 条摘自 Docs/施工图纸.md §十三，第 10-13 条为阶段 0 独有，第 14 条为本轮新增：

1. 不要让 View 直接调用后端 API（前端禁区）
2. 不要让 SyncService 绕过 Repository 直接写 SwiftData（前端禁区）
3. 不要把远端拉取的数据标 dirty（前端禁区）
4. 不要直接 hard delete 用户删除的数据（后端业务模块必须 soft delete）
5. 不要让 `POST /tickets` 绕过查重（ticket 模块强制调用 `find_exact_duplicate`）
6. 不要用两个数组维护图片本地路径和远端 URL 的对应关系（前端禁区）
7. 不要同时使用 `is_deleted` 和 `deleted_at` 两套可见性规则（业务表统一 `deleted_at`，用户表保留 `is_deleted`）
8. 不要在普通状态接口里随意开放 `exported` 状态转换（用 `can_transition` 守护）
9. 不要把 Loading/Error/Empty 视觉打磨阻塞主链路（前端禁区）
10. 不要引入 Alembic（用手工 SQL 迁移 `scripts/migrations/`）
11. 不要改 auth 模块的 `is_deleted` 依赖（auth 的 19 项安全修复已依赖它）
12. 不要在阶段 0 实现业务接口（6 个业务模块留到阶段 1）
13. 不要修改 iOS 仓库（本阶段所有改动在 `backend/` 独立 git 仓库）
14. 不要让枚举 DB 存储 int / 字符串混用（统一存字符串，见第 4 节）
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
0a 字段迁移（第一步先建测试基建 conftest.py + pytest 配置，0a/0b/0c 验收都依赖测试能跑）
  ↓（必须先有 deleted_at 字段，0d 的 filter_visible 才能跑）
0b 枚举映射
  ↓（0b 与 0c 互相独立，无依赖；串行仅为保守）
0c 响应规范
  ↓（0d 的 success_page 会用 PageResponse）
0d 通用工具
  ↓（依赖 0a 的 deleted_at + 0c 的 PageResponse；测试基建已在 0a 建好）
0e 契约冻结文档
  ↓（依赖前面 4 项的实现细节都定型）
```

每个工作项派一个 implementer subagent + spec reviewer + code quality reviewer。

> 备注：0b 与 0c 互不依赖，理论上可并行以缩短周期；但地基阶段改动面小，保守串行更省心智，不强制并行。

**预估 commit 数：** 5 个（每工作项 1 个）+ 可能的小修 commit。

---

## 四、红线与禁区

### 通用禁区（摘自 Docs/施工图纸.md §十三，共 9 条）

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
14. **不要让枚举 DB 存储 int / 字符串混用**：统一存字符串（与 iOS rawValue 一致），见 0b 决策与契约第 4 节。

---

## 五、风险与缓解

| 风险 | 缓解 |
|---|---|
| 字段迁移破坏 auth 模块 | BaseModel 拆三层，用户表保留 `is_deleted`；auth 模块完全不改动 |
| `is_deleted → deleted_at` 数据迁移丢数据 | 迁移 SQL 必须「先 UPDATE 回填 `deleted_at`（搬运 `is_deleted=1` 的行），再 DROP COLUMN」；严禁直接 DROP，否则软删墓碑永久丢失。注：回填用 `NOW()` 会丢失原始软删时间戳，但当前无 audit log，属合理兜底 |
| SQLite 单测与 MySQL 行为差异（JSON / DateTime / collation） | 关键路径（查重 / deleted_at 过滤 / UUID 大小写）补 MySQL 集成测试（Docker compose）|
| 枚举白名单与 iOS 端不一致 | `can_transition` 的允许路径必须与 `Docs/FOUNDATION.md §2.2` 字面对齐 |
| 契约文档与代码不同步 | 契约文档引用路径而非复述，代码变更时文档自动指向最新源 |
| 阶段 1 subagent 不读契约 | 主会话在派发每个阶段 1 任务时，prompt 必须显式包含"必读 `backend/docs/plans/phase-0-contract.md`"|

---

## 六、验收

阶段 0 完成的标志：

- [ ] 0a：4 张业务表 schema 已迁移（含 `tickets.status` 改字符串、墓碑回填），`scripts/init_db.sql` + `scripts/migrations/001_sync_fields.sql` 都能跑通
- [ ] 0b：`app/utils/enum_mapping.py` 校验集 + 状态转换白名单单测全绿（已删 int 映射）
- [ ] 0c：`PageResponse` 输出 camelCase，`success` / `error` / `success_page` 就位，成功无数据响应恒含 `data: null`
- [ ] 0d：`app/utils/query.py` + `app/services/duplicate.py` 单测全绿，pytest 基建（conftest / asyncio 配置）就位
- [ ] 0e：`backend/docs/plans/phase-0-contract.md` 完成（含完整 14 条禁区），主会话评审通过
- [ ] 现有 5 个 auth 接口回归测试不挂
- [ ] backend 仓库新增 5 个 commit（每工作项 1 个）
- [ ] 阶段 1 启动条件就绪：6 个业务模块可以并行开发

---

## 七、下一步

阶段 0 完成后，启动阶段 1（详见 `Docs/施工排期表.md §阶段 1`）：

- 批次 A：entity / ticket / trip / file / settings 5 路并行
- 批次 B：sync skeleton → sync integration

每个模块在阶段 0 地基上独立开发，强制遵守 `phase-0-contract.md`。
