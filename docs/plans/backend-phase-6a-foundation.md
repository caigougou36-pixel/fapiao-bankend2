# 后端 Phase 6-a：基础框架完善 + 核心业务模块 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在已搭建的 FastAPI 骨架上，完善数据模型（对齐 FOUNDATION.md 七状态机）、补齐测试基础设施、实现报销主体/票据/文件上传/查重四个核心业务模块，为后续云同步（Phase 6-b）打基础。

**Architecture:** 沿用现有分层（routes→services→models→schemas）。每个业务模块独立 router/service/schema，通过 `app/main.py` 注册。测试使用 pytest + httpx 的 ASGI transport，内存 SQLite 数据库（aiosqlite）隔离测试数据。

**Tech Stack:** FastAPI, SQLAlchemy 2.0 async, Pydantic V2, pytest, httpx, aiosqlite

---

## 前置说明

### 现有代码位置

所有路径相对于 `/Users/jjz/Desktop/发票报销/backend/`。

### 现有模型文件结构（重要）

当前 `models/ticket.py` **包含 4 个类**：`Ticket`、`ReimbursementEntity`、`Trip`、`DuplicateBlacklist`。
因此 `from app.models.ticket import ReimbursementEntity, Trip` 是合法的。
Task 0 会将它们拆分到独立文件，拆分后导入路径变为 `from app.models.reimbursement_entity import ReimbursementEntity`。

### FOUNDATION.md 关键差异（需修复）

1. 现有 `models/ticket.py` 的 `status` 字段注释是四态（0-3），FOUNDATION.md 定义了 **7 种票据状态**。Task 1 修复。
2. 现有 4 个模型挤在同一个 `ticket.py` 里，需拆分到独立文件。Task 0 修复。

### 状态码映射（对齐 FOUNDATION.md §2.1）

```python
TICKET_STATUS = {
    "unreimbursed": 0,   # 未报销
    "exported": 1,       # 已导出
    "reimbursed": 2,     # 已报销
    "voided": 3,         # 已作废
    "pendingReceipt": 4, # 待补票
    "pendingConfirm": 5, # 待确认
    "noReceipt": 6,      # 无票
}
```

### 消费类别枚举（FOUNDATION.md §3.4）

```python
EXPENSE_CATEGORY = {
    "transport": "交通",
    "hotel": "住宿",
    "dining": "餐饮",
    "office": "办公",
    "other": "其他",
}
```

---

## 文件结构

### 新增文件

| 路径 | 职责 |
|---|---|
| `backend/pytest.ini` | pytest 配置（asyncio_mode=auto，testpaths） |
| `backend/tests/__init__.py` | 测试包标识 |
| `backend/tests/conftest.py` | pytest fixtures：测试 app、测试 db、认证 token |
| `backend/tests/test_health.py` | 健康检查测试 |
| `backend/tests/test_auth.py` | 认证模块测试 |
| `backend/tests/test_entity.py` | 报销主体测试 |
| `backend/tests/test_ticket.py` | 票据 CRUD + 状态机测试 |
| `backend/tests/test_file_upload.py` | 文件上传测试 |
| `backend/tests/test_duplicate.py` | 查重逻辑测试 |
| `backend/app/schemas/enums.py` | 状态枚举常量（集中管理） |
| `backend/app/schemas/entity.py` | 报销主体校验模型 |
| `backend/app/schemas/ticket.py` | 票据校验模型 |
| `backend/app/schemas/file.py` | 文件上传响应模型 |
| `backend/app/services/entity.py` | 报销主体业务逻辑 |
| `backend/app/services/ticket.py` | 票据业务逻辑 + 状态机校验 |
| `backend/app/services/duplicate.py` | 查重服务（精确/疑似/黑名单） |
| `backend/app/routes/entity.py` | 报销主体路由 |
| `backend/app/routes/ticket.py` | 票据路由 |
| `backend/app/routes/file.py` | 文件上传路由 |

### 修改文件

| 路径 | 改动 |
|---|---|
| `backend/app/models/ticket.py` | 拆分后只保留 Ticket；status 注释改为 7 态 |
| `backend/app/models/reimbursement_entity.py` | 新建（从 ticket.py 拆出） |
| `backend/app/models/trip.py` | 新建（从 ticket.py 拆出） |
| `backend/app/models/duplicate_blacklist.py` | 新建（从 ticket.py 拆出） |
| `backend/app/models/user.py` | 无需改动（已对齐） |
| `backend/app/main.py` | 注册新路由：entity、ticket、file |
| `backend/requirements.txt` | 新增 pytest、httpx、aiosqlite |

---

## Task 0: 拆分模型文件（4 个类 → 4 个文件）

**Files:**
- Create: `backend/app/models/reimbursement_entity.py`
- Create: `backend/app/models/trip.py`
- Create: `backend/app/models/duplicate_blacklist.py`
- Modify: `backend/app/models/ticket.py`（只保留 Ticket 类）
- Modify: `backend/app/models/__init__.py`（统一导出）

- [ ] **Step 1: 创建 reimbursement_entity.py**

Create `backend/app/models/reimbursement_entity.py`:

```python
"""报销主体模型"""
from sqlalchemy import String, Integer, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import BaseModel


class ReimbursementEntity(BaseModel):
    """报销主体表"""
    __tablename__ = "reimbursement_entities"
    __table_args__ = (
        {"comment": "报销主体表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="主体名称")
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="主体类型")
    theme_color: Mapped[str | None] = mapped_column(String(20), nullable=True, comment="主题色")
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否默认")
```

- [ ] **Step 2: 创建 trip.py**

Create `backend/app/models/trip.py`:

```python
"""出差行程模型"""
from sqlalchemy import String, Integer, DateTime, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import BaseModel


class Trip(BaseModel):
    """出差行程表"""
    __tablename__ = "trips"
    __table_args__ = (
        {"comment": "出差行程表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="报销主体ID")
    title: Mapped[str] = mapped_column(String(200), nullable=False, comment="行程标题")
    destination: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="目的地")
    start_date: Mapped[str | None] = mapped_column(DateTime, nullable=True, comment="开始日期")
    end_date: Mapped[str | None] = mapped_column(DateTime, nullable=True, comment="结束日期")
    company: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="出差公司")
    has_budget: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否有预算")
    budget_items: Mapped[str | None] = mapped_column(Text, nullable=True, comment="预算明细（JSON）")
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    calendar_event_id: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="日历事件ID")
    reminder_id: Mapped[str | None] = mapped_column(String(100), nullable=True, comment="提醒ID")
```

- [ ] **Step 3: 创建 duplicate_blacklist.py**

Create `backend/app/models/duplicate_blacklist.py`:

```python
"""查重黑名单模型"""
from sqlalchemy import String, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import BaseModel


class DuplicateBlacklist(BaseModel):
    """查重黑名单表"""
    __tablename__ = "duplicate_blacklist"
    __table_args__ = (
        {"comment": "查重黑名单表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    invoice_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True, comment="发票号码")
    source_ticket_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="来源票据ID")
    expires_at: Mapped[str | None] = mapped_column(DateTime, nullable=True, comment="过期时间（默认1年）")
```

- [ ] **Step 4: 精简 ticket.py（只保留 Ticket 类）**

Overwrite `backend/app/models/ticket.py`，只保留 Ticket 类，同时修复 status 注释：

```python
"""票据模型"""
from sqlalchemy import String, Integer, Numeric, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import BaseModel


class Ticket(BaseModel):
    """票据表"""
    __tablename__ = "tickets"
    __table_args__ = (
        {"comment": "票据表", "mysql_charset": "utf8mb4", "mysql_engine": "InnoDB"},
    )

    user_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True, comment="用户ID")
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True, comment="报销主体ID")
    trip_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="出差行程ID")
    invoice_number: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True, comment="发票号码")
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0, comment="金额")
    original_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True, comment="原始金额")
    expense_date: Mapped[str | None] = mapped_column(DateTime, nullable=True, comment="消费日期")
    merchant_name: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="商户名称")
    category: Mapped[str | None] = mapped_column(String(50), nullable=True, comment="消费类别")
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="状态：0未报销 1已导出 2已报销 3已作废 4待补票 5待确认 6无票")
    image_paths: Mapped[str | None] = mapped_column(Text, nullable=True, comment="图片路径（JSON数组）")
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="备注")
    source_record_id: Mapped[str | None] = mapped_column(String(36), nullable=True, comment="来源记录ID（补票关联）")
    is_anomalous: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="异常标记：0正常 1异常")
    status_changed_at: Mapped[str | None] = mapped_column(DateTime, nullable=True, comment="状态变更时间")
    exported_at: Mapped[str | None] = mapped_column(DateTime, nullable=True, comment="导出时间")
```

- [ ] **Step 5: 更新 models/__init__.py 统一导出**

Overwrite `backend/app/models/__init__.py`:

```python
"""数据模型统一导出"""
from app.models.user import User
from app.models.user_settings import UserSettings
from app.models.ticket import Ticket
from app.models.reimbursement_entity import ReimbursementEntity
from app.models.trip import Trip
from app.models.duplicate_blacklist import DuplicateBlacklist

__all__ = [
    "User",
    "UserSettings",
    "Ticket",
    "ReimbursementEntity",
    "Trip",
    "DuplicateBlacklist",
]
```

- [ ] **Step 6: 全局更新导入路径**

所有引用 `from app.models.ticket import ReimbursementEntity/Trip/DuplicateBlacklist` 的地方改为独立导入：

- `app/database/session.py` 第 `from app.models import user, user_settings, ticket` 改为：
  ```python
  from app.models import (
      user, user_settings,
      ticket, reimbursement_entity, trip, duplicate_blacklist,
  )
  ```

- `app/admin/views.py` 改为：
  ```python
  from app.models.user import User
  from app.models.user_settings import UserSettings
  from app.models.ticket import Ticket
  from app.models.reimbursement_entity import ReimbursementEntity
  from app.models.trip import Trip
  from app.models.duplicate_blacklist import DuplicateBlacklist
  ```

- [ ] **Step 7: 验证应用可启动**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -c "from app.main import app; print('OK')"
```
Expected: `OK`（无导入错误）

- [ ] **Step 8: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/models/
git commit -m "refactor(backend): 拆分模型文件，每个表独立文件"
```

---

## Task 1: 添加测试依赖与枚举常量

**Files:**
- Modify: `backend/requirements.txt`
- Create: `backend/app/schemas/enums.py`
- Create: `backend/tests/__init__.py`

- [ ] **Step 1: 添加测试依赖到 requirements.txt**

在 `backend/requirements.txt` 末尾追加：

```text

# ==================== 开发/测试依赖 ====================
pytest==8.3.4
pytest-asyncio==0.25.2
httpx==0.28.1
aiosqlite==0.20.0
```

- [ ] **Step 2: 创建枚举常量文件**

Create `backend/app/schemas/enums.py`:

```python
"""
枚举常量定义
与 iOS 客户端 FOUNDATION.md §3.4 枚举完全对齐
"""

# ==================== 票据状态（7种）====================
# 对应 FOUNDATION.md §2.1
TICKET_STATUS_UNREIMBURSED = 0      # 未报销
TICKET_STATUS_EXPORTED = 1          # 已导出
TICKET_STATUS_REIMBURSED = 2        # 已报销
TICKET_STATUS_VOIDED = 3            # 已作废
TICKET_STATUS_PENDING_RECEIPT = 4   # 待补票
TICKET_STATUS_PENDING_CONFIRM = 5   # 待确认
TICKET_STATUS_NO_RECEIPT = 6        # 无票

# 状态 → 中文名映射
TICKET_STATUS_NAMES = {
    0: "未报销",
    1: "已导出",
    2: "已报销",
    3: "已作废",
    4: "待补票",
    5: "待确认",
    6: "无票",
}

# 参与金额统计的状态（FOUNDATION.md §2.3 participatesInAmount）
PARTICIPATES_IN_AMOUNT = {0, 1, 2, 3, 4, 5}  # 除"无票"外都参与

# 参与进度条总填充的状态（已报销 + 已导出 + 已作废）
PROGRESS_BAR_FILLED = {1, 2, 3}

# ==================== 消费类别 ====================
EXPENSE_CATEGORY_TRANSPORT = "transport"
EXPENSE_CATEGORY_HOTEL = "hotel"
EXPENSE_CATEGORY_DINING = "dining"
EXPENSE_CATEGORY_OFFICE = "office"
EXPENSE_CATEGORY_OTHER = "other"

EXPENSE_CATEGORY_NAMES = {
    "transport": "交通",
    "hotel": "住宿",
    "dining": "餐饮",
    "office": "办公",
    "other": "其他",
}

# ==================== 报销主体类型 ====================
ENTITY_TYPE_COMPANY = "company"
ENTITY_TYPE_PERSONAL = "personal"

# ==================== 合法状态转换路径 ====================
# 对应 FOUNDATION.md §2.2，key = (from_status, action)
VALID_STATUS_TRANSITIONS = {
    # 无票 → 未报销（补了发票） / 无票 → 待补票（标记待补票）
    (6, "add_invoice"): 0,
    (6, "request_receipt"): 4,  # 无票 → 待补票
    (4, "add_invoice"): 0,      # 待补票 → 未报销（上传发票）
    (4, "cancel"): 6,           # 待补票 → 无票（回退）
    # 待确认 → 未报销
    (5, "confirm"): 0,
    # 未报销 → 已导出 / 已报销（直报）
    (0, "export"): 1,
    (0, "direct_reimburse"): 2,
    # 已导出 → 已报销 / 未报销（撤回）
    (1, "confirm_reimbursed"): 2,
    (1, "withdraw"): 0,
    # 已报销 → 未报销（撤回）
    (2, "withdraw"): 0,
    # 已作废 → 未报销（撤销作废）
    (3, "unvoid"): 0,
    # 多种状态 → 已作废（不含无票和待确认）
    (0, "void"): 3,
    (1, "void"): 3,
    (2, "void"): 3,
    (4, "void"): 3,
}
```

- [ ] **Step 3: 创建 tests 包**

Create `backend/tests/__init__.py` (empty file):

```python
```

- [ ] **Step 4: 安装新依赖**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && pip install -r requirements.txt
```
Expected: 成功安装 pytest, httpx, aiosqlite

- [ ] **Step 5: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/schemas/enums.py tests/__init__.py requirements.txt
git commit -m "feat(backend): 添加测试依赖与票据状态枚举常量"
```

---

## Task 2: 搭建测试基础设施

**Files:**
- Create: `backend/pytest.ini`（pytest 异步模式配置，替代废弃的 event_loop fixture）
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_health.py`

- [ ] **Step 1: 创建 pytest.ini（替代废弃的 event_loop fixture）**

Create `backend/pytest.ini`:

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
```

> **背景：** pytest-asyncio 0.25+ 已废弃 `event_loop` fixture。
> 用 `asyncio_mode = auto` 让所有 `async def test_...` 自动作为异步测试执行，
> 无需在每个测试函数上加 `@pytest.mark.asyncio`（但保留也不报错）。

- [ ] **Step 2: 创建 conftest.py**

Create `backend/tests/conftest.py`:

```python
"""
pytest 全局 fixtures
- 使用内存 SQLite 隔离测试数据
- 提供 async_client 用于 ASGI 测试
- 提供认证 token 用于需登录的接口

⚠️ 不再定义 event_loop fixture（pytest-asyncio 0.25+ 已废弃）
   异步模式由 backend/pytest.ini 的 asyncio_mode=auto 控制
"""
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.database.base import Base
from app.database.session import get_db
from app.main import app
# 导入所有模型，确保 Base.metadata 包含全部表定义
from app.models import (
    user, user_settings,
    ticket, reimbursement_entity, trip, duplicate_blacklist,
)  # noqa: F401
from app.utils.security import create_access_token


@pytest_asyncio.fixture
async def test_db():
    """内存数据库，每个测试函数独立"""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    TestSessionLocal = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )

    async def override_get_db():
        async with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestSessionLocal

    app.dependency_overrides.clear()
    await engine.dispose()


@pytest_asyncio.fixture
async def client(test_db):
    """带测试数据库的 HTTP 客户端"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_token(test_db):
    """创建测试用户并返回 access_token"""
    from app.models.user import User

    async with test_db() as session:
        test_user = User(
            id="test-user-001",
            phone="13800000001",
            nickname="测试用户",
            status=1,
        )
        session.add(test_user)
        await session.commit()

    return create_access_token("test-user-001")


@pytest_asyncio.fixture
async def auth_client(client, auth_token):
    """带认证头的 HTTP 客户端"""
    client.headers["Authorization"] = f"Bearer {auth_token}"
    yield client
```

- [ ] **Step 3: 写健康检查测试**

Create `backend/tests/test_health.py`:

```python
"""健康检查接口测试"""
import pytest


@pytest.mark.asyncio
async def test_root_health_check(client):
    """测试根路径健康检查"""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["code"] == 200
    assert data["msg"] == "ok"
    assert data["data"]["status"] == "running"


@pytest.mark.asyncio
async def test_api_health_check(client):
    """测试 API 健康检查"""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["code"] == 200
    assert data["data"]["status"] == "healthy"
```

- [ ] **Step 4: 运行测试验证通过**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -m pytest tests/test_health.py -v
```
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add pytest.ini tests/conftest.py tests/test_health.py
git commit -m "test(backend): 添加测试基础设施（pytest.ini + conftest）与健康检查测试"
```

---

## Task 3: 补充认证模块测试

**Files:**
- Create: `backend/tests/test_auth.py`

- [ ] **Step 1: 写认证测试**

Create `backend/tests/test_auth.py`:

```python
"""认证模块测试"""
import pytest


@pytest.mark.asyncio
async def test_sms_login_success(client):
    """测试短信验证码登录（开发模式验证码 123456）"""
    # 先发送验证码
    resp = await client.post(
        "/api/v1/auth/sms/send",
        json={"phone": "13900000001"},
    )
    assert resp.status_code == 200
    assert resp.json()["code"] == 200

    # 登录
    resp = await client.post(
        "/api/v1/auth/login/sms",
        json={"phone": "13900000001", "code": "123456"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["phone"] == "13900000001"


@pytest.mark.asyncio
async def test_sms_login_invalid_phone(client):
    """测试非法手机号"""
    resp = await client.post(
        "/api/v1/auth/login/sms",
        json={"phone": "123", "code": "123456"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_sms_login_invalid_code(client):
    """测试错误验证码格式"""
    resp = await client.post(
        "/api/v1/auth/login/sms",
        json={"phone": "13900000001", "code": "abc"},
    )
    # Pydantic min_length=4 max_length=6 不拦截 "abc"（长度3<4 → 422）
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_token_refresh_success(client):
    """测试令牌刷新"""
    # 先登录拿 token
    login_resp = await client.post(
        "/api/v1/auth/login/sms",
        json={"phone": "13900000002", "code": "123456"},
    )
    refresh_token = login_resp.json()["data"]["refresh_token"]

    # 刷新
    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "access_token" in data
    assert "refresh_token" in data


@pytest.mark.asyncio
async def test_logout_requires_auth(client):
    """测试未认证访问 logout"""
    resp = await client.post("/api/v1/auth/logout")
    assert resp.status_code == 401 or resp.status_code == 403


@pytest.mark.asyncio
async def test_logout_with_token(auth_client):
    """测试带认证退出登录"""
    resp = await auth_client.post("/api/v1/auth/logout")
    assert resp.status_code == 200
    assert resp.json()["msg"] == "退出登录成功"
```

- [ ] **Step 2: 运行测试**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -m pytest tests/test_auth.py -v
```
Expected: 6 passed

- [ ] **Step 3: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add tests/test_auth.py
git commit -m "test(backend): 添加认证模块测试覆盖"
```

---

## Task 4: 报销主体 — Schema + Service

**Files:**
- Create: `backend/app/schemas/entity.py`
- Create: `backend/app/services/entity.py`

- [ ] **Step 1: 写报销主体 Schema**

Create `backend/app/schemas/entity.py`:

```python
"""
报销主体数据校验模型
对应 FOUNDATION.md §3.3
"""
from pydantic import BaseModel, Field
from typing import Optional


class EntityCreateRequest(BaseModel):
    """创建报销主体"""
    name: str = Field(..., min_length=1, max_length=100, description="主体名称")
    entity_type: str = Field(
        default="personal",
        pattern=r"^(company|personal)$",
        description="主体类型：company/personal",
    )
    theme_color: str = Field(
        default="#d4919a",
        max_length=20,
        description="主题色（十六进制色值）",
    )


class EntityUpdateRequest(BaseModel):
    """更新报销主体"""
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    entity_type: Optional[str] = Field(
        default=None, pattern=r"^(company|personal)$"
    )
    theme_color: Optional[str] = Field(default=None, max_length=20)


class EntityResponse(BaseModel):
    """报销主体响应（字段类型对齐 models/*.py 的 SQLAlchemy 类型）"""
    id: str = Field(..., description="主体ID")
    name: str = Field(..., description="主体名称")
    entity_type: Optional[str] = Field(default=None, description="主体类型（模型允许为空）")
    theme_color: Optional[str] = Field(default=None, description="主题色")
    is_default: bool = Field(default=False, description="是否默认")

    class Config:
        from_attributes = True
```

- [ ] **Step 2: 写报销主体 Service**

Create `backend/app/services/entity.py`:

```python
"""
报销主体业务逻辑
对应 FOUNDATION.md §4.3 删除规则
"""
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from app.models.reimbursement_entity import ReimbursementEntity
from app.models.ticket import Ticket
from app.models.trip import Trip
from app.schemas.entity import EntityCreateRequest, EntityUpdateRequest

logger = logging.getLogger(__name__)


class EntityService:
    """报销主体服务"""

    @staticmethod
    async def list_entities(db: AsyncSession, user_id: str) -> list:
        """获取用户的所有报销主体"""
        result = await db.execute(
            select(ReimbursementEntity)
            .where(ReimbursementEntity.user_id == user_id)
            .where(ReimbursementEntity.is_deleted == 0)
            .order_by(ReimbursementEntity.created_at)
        )
        return list(result.scalars().all())

    @staticmethod
    async def create_entity(
        db: AsyncSession, user_id: str, req: EntityCreateRequest
    ) -> ReimbursementEntity:
        """创建报销主体"""
        entity = ReimbursementEntity(
            user_id=user_id,
            name=req.name,
            entity_type=req.entity_type,
            theme_color=req.theme_color,
            is_default=False,  # 对齐 Boolean 类型（不是 0）
        )
        db.add(entity)
        await db.flush()
        logger.info(f"用户 {user_id} 创建报销主体: {req.name}")
        return entity

    @staticmethod
    async def get_entity(db: AsyncSession, entity_id: str, user_id: str):
        """获取单个报销主体（校验归属）"""
        result = await db.execute(
            select(ReimbursementEntity)
            .where(ReimbursementEntity.id == entity_id)
            .where(ReimbursementEntity.user_id == user_id)
            .where(ReimbursementEntity.is_deleted == 0)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def update_entity(
        db: AsyncSession, entity_id: str, user_id: str, req: EntityUpdateRequest
    ):
        """更新报销主体"""
        entity = await EntityService.get_entity(db, entity_id, user_id)
        if not entity:
            return None

        if req.name is not None:
            entity.name = req.name
        if req.entity_type is not None:
            entity.entity_type = req.entity_type
        if req.theme_color is not None:
            entity.theme_color = req.theme_color
        await db.flush()
        return entity

    @staticmethod
    async def check_can_delete(db: AsyncSession, entity_id: str, user_id: str) -> tuple[bool, str]:
        """
        检查是否可删除（FOUNDATION.md §4.3）
        返回 (can_delete, reason)
        """
        # 检查主体数量（仅剩1个不可删）
        count_result = await db.execute(
            select(func.count())
            .select_from(ReimbursementEntity)
            .where(ReimbursementEntity.user_id == user_id)
            .where(ReimbursementEntity.is_deleted == 0)
        )
        if count_result.scalar() <= 1:
            return False, "仅剩1个报销主体，不可删除"

        # 有已报销或已导出票据 → 不可删除
        blocked_result = await db.execute(
            select(func.count())
            .select_from(Ticket)
            .where(Ticket.entity_id == entity_id)
            .where(Ticket.is_deleted == 0)
            .where(Ticket.status.in_([1, 2]))  # 已导出、已报销
        )
        if blocked_result.scalar() > 0:
            return False, "存在已报销或已导出票据，建议保留"

        return True, ""

    @staticmethod
    async def delete_entity(db: AsyncSession, entity_id: str, user_id: str) -> bool:
        """
        删除报销主体（软删除）
        FOUNDATION.md §4.3：
        - 级联删除该主体下所有 Trip
        - 删除该主体下所有 Ticket（check_can_delete 已确保无已报销/已导出票据）
        - 被删票据的发票号进查重黑名单（FOUNDATION.md §4.1）
        """
        can_delete, _ = await EntityService.check_can_delete(db, entity_id, user_id)
        if not can_delete:
            return False

        # 先查出有发票号的票据（软删除前），用于加入黑名单
        tickets_result = await db.execute(
            select(Ticket)
            .where(Ticket.entity_id == entity_id)
            .where(Ticket.user_id == user_id)
            .where(Ticket.is_deleted == 0)
            .where(Ticket.invoice_number.isnot(None))
        )
        tickets_to_blacklist = tickets_result.scalars().all()

        # 软删除主体
        await db.execute(
            update(ReimbursementEntity)
            .where(ReimbursementEntity.id == entity_id)
            .values(is_deleted=1)
        )
        # 级联软删除 Trip（必须加 is_deleted 过滤，避免重复置 1）
        await db.execute(
            update(Trip)
            .where(Trip.entity_id == entity_id)
            .where(Trip.is_deleted == 0)
            .values(is_deleted=1)
        )
        # 级联软删除 Ticket（check_can_delete 已确保无已报销/已导出）
        await db.execute(
            update(Ticket)
            .where(Ticket.entity_id == entity_id)
            .where(Ticket.is_deleted == 0)
            .values(is_deleted=1)
        )
        # 发票号加入查重黑名单（与单票删除规则一致）
        from app.services.duplicate import DuplicateCheckService
        for t in tickets_to_blacklist:
            await DuplicateCheckService.add_to_blacklist(
                db, user_id, t.invoice_number, str(t.id)
            )

        await db.flush()
        logger.info(
            f"用户 {user_id} 删除报销主体: {entity_id}"
            f"（含 Trip + Ticket，{len(tickets_to_blacklist)} 个发票号进黑名单）"
        )
        return True
```

- [ ] **Step 3: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/schemas/entity.py app/services/entity.py
git commit -m "feat(backend): 报销主体 schema 与 service 层"
```

---

## Task 5: 报销主体 — 路由 + 注册 + 测试

**Files:**
- Create: `backend/app/routes/entity.py`
- Modify: `backend/app/main.py:84` (注册路由)
- Create: `backend/tests/test_entity.py`

- [ ] **Step 1: 写报销主体路由**

Create `backend/app/routes/entity.py`:

```python
"""
报销主体路由
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.schemas.entity import (
    EntityCreateRequest,
    EntityUpdateRequest,
    EntityResponse,
)
from app.schemas.response import ResponseBase
from app.services.entity import EntityService
from app.utils.security import get_current_user
from app.utils.response import success

router = APIRouter(prefix="/api/v1/entities", tags=["报销主体"])


@router.get("", summary="获取报销主体列表", response_model=ResponseBase)
async def list_entities(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的所有报销主体"""
    entities = await EntityService.list_entities(db, current_user["user_id"])
    return success(
        data=[
            {
                "id": str(e.id),
                "name": e.name,
                "entity_type": e.entity_type,
                "theme_color": e.theme_color,
                "is_default": e.is_default,
            }
            for e in entities
        ]
    )


@router.post("", summary="创建报销主体", response_model=ResponseBase, status_code=201)
async def create_entity(
    req: EntityCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建报销主体"""
    entity = await EntityService.create_entity(db, current_user["user_id"], req)
    return success(
        data={
            "id": str(entity.id),
            "name": entity.name,
            "entity_type": entity.entity_type,
            "theme_color": entity.theme_color,
            "is_default": entity.is_default,
        },
        msg="创建成功",
    )


@router.put("/{entity_id}", summary="更新报销主体", response_model=ResponseBase)
async def update_entity(
    entity_id: str,
    req: EntityUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新报销主体"""
    entity = await EntityService.update_entity(
        db, entity_id, current_user["user_id"], req
    )
    if not entity:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="报销主体不存在")
    return success(
        data={
            "id": str(entity.id),
            "name": entity.name,
            "entity_type": entity.entity_type,
            "theme_color": entity.theme_color,
            "is_default": entity.is_default,
        },
        msg="更新成功",
    )


@router.delete("/{entity_id}", summary="删除报销主体", response_model=ResponseBase)
async def delete_entity(
    entity_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除报销主体（含级联规则）"""
    can_delete, reason = await EntityService.check_can_delete(
        db, entity_id, current_user["user_id"]
    )
    if not can_delete:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=reason)

    await EntityService.delete_entity(db, entity_id, current_user["user_id"])
    return success(msg="删除成功")
```

- [ ] **Step 2: 在 main.py 注册路由**

Modify `backend/app/main.py`, 找到第 22 行附近的 `from app.routes import auth`，改为：

```python
from app.routes import auth, entity, ticket
```

找到第 84 行附近的 `app.include_router(auth.router)`，在下方添加：

```python
app.include_router(entity.router)
app.include_router(ticket.router)
```

> 注意：`ticket` 路由模块在 Task 8 创建。本 Task 先只加 `entity`，Task 8 再补 `ticket`。当前步骤只加 entity：

```python
from app.routes import auth, entity
...
app.include_router(auth.router)
app.include_router(entity.router)
```

- [ ] **Step 3: 写报销主体测试**

Create `backend/tests/test_entity.py`:

```python
"""报销主体模块测试"""
import pytest


@pytest.mark.asyncio
async def test_list_entities_empty(auth_client):
    """测试空列表（新用户无主体）"""
    resp = await auth_client.get("/api/v1/entities")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


@pytest.mark.asyncio
async def test_create_entity(auth_client):
    """测试创建报销主体"""
    resp = await auth_client.post(
        "/api/v1/entities",
        json={"name": "公司A", "entity_type": "company", "theme_color": "#d4919a"},
    )
    assert resp.status_code == 201
    data = resp.json()["data"]
    assert data["name"] == "公司A"
    assert data["entity_type"] == "company"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_entity_invalid_type(auth_client):
    """测试非法主体类型"""
    resp = await auth_client.post(
        "/api/v1/entities",
        json={"name": "测试", "entity_type": "invalid"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_update_entity(auth_client):
    """测试更新报销主体"""
    # 先创建
    create_resp = await auth_client.post(
        "/api/v1/entities",
        json={"name": "旧名称", "entity_type": "personal"},
    )
    entity_id = create_resp.json()["data"]["id"]

    # 更新
    resp = await auth_client.put(
        f"/api/v1/entities/{entity_id}",
        json={"name": "新名称"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "新名称"


@pytest.mark.asyncio
async def test_update_nonexistent_entity(auth_client):
    """测试更新不存在的主体"""
    resp = await auth_client.put(
        "/api/v1/entities/nonexistent-id",
        json={"name": "测试"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_last_entity_blocked(auth_client):
    """测试删除最后一个主体被拦截"""
    # 创建唯一一个主体
    create_resp = await auth_client.post(
        "/api/v1/entities",
        json={"name": "唯一主体"},
    )
    entity_id = create_resp.json()["data"]["id"]

    # 尝试删除 → 应被拦截
    resp = await auth_client.delete(f"/api/v1/entities/{entity_id}")
    assert resp.status_code == 400
    assert "不可删除" in resp.json()["detail"]
```

- [ ] **Step 4: 运行测试**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -m pytest tests/test_entity.py -v
```
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/routes/entity.py app/main.py tests/test_entity.py
git commit -m "feat(backend): 报销主体路由 + 注册 + 测试"
```

---

## Task 6: 票据 — Schema

**Files:**
- Create: `backend/app/schemas/ticket.py`

- [ ] **Step 1: 写票据 Schema**

Create `backend/app/schemas/ticket.py`:

```python
"""
票据数据校验模型
对应 FOUNDATION.md §3.1
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class TicketCreateRequest(BaseModel):
    """创建票据"""
    entity_id: str = Field(..., description="报销主体ID")
    invoice_number: Optional[str] = Field(default=None, max_length=50, description="发票号码")
    amount: float = Field(..., ge=0, le=9999999999.99, description="金额")
    expense_date: datetime = Field(..., description="消费日期")
    merchant_name: Optional[str] = Field(default=None, max_length=200, description="商户名称")
    category: str = Field(
        default="other",
        pattern=r"^(transport|hotel|dining|office|other)$",
        description="消费类别",
    )
    status: int = Field(default=0, ge=0, le=6, description="票据状态（0-6）")
    image_paths: list[str] = Field(default_factory=list, description="图片路径列表")
    notes: Optional[str] = Field(default=None, max_length=500)
    trip_id: Optional[str] = Field(default=None, description="关联出差ID")


class TicketUpdateRequest(BaseModel):
    """更新票据"""
    invoice_number: Optional[str] = Field(default=None, max_length=50)
    amount: Optional[float] = Field(default=None, ge=0, le=9999999999.99)
    expense_date: Optional[datetime] = None
    merchant_name: Optional[str] = Field(default=None, max_length=200)
    category: Optional[str] = Field(
        default=None, pattern=r"^(transport|hotel|dining|office|other)$"
    )
    notes: Optional[str] = Field(default=None, max_length=500)
    trip_id: Optional[str] = None


class TicketStatusChangeRequest(BaseModel):
    """状态变更请求"""
    action: str = Field(
        ...,
        description=(
            "状态变更动作：add_invoice, cancel, confirm, export, "
            "direct_reimburse, confirm_reimbursed, withdraw, void, unvoid"
        ),
    )


class TicketResponse(BaseModel):
    """票据响应"""
    id: str
    entity_id: str
    trip_id: Optional[str] = None
    invoice_number: Optional[str] = None
    amount: float
    original_amount: Optional[float] = None
    expense_date: str
    merchant_name: Optional[str] = None
    category: Optional[str] = None
    status: int
    status_name: str
    image_paths: list[str]
    notes: Optional[str] = None
    source_record_id: Optional[str] = None
    is_anomalous: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class DuplicateCheckRequest(BaseModel):
    """
    查重校验请求（所有字段可选）
    - 不再复用 TicketCreateRequest，避免 entity_id/amount/expense_date 等必填字段
    - 支持单独精确查重（只传 invoice_number）或疑似查重（三要素）
    - exclude_ticket_id 用于编辑场景排除自身票据
    """
    invoice_number: Optional[str] = Field(default=None, max_length=50, description="发票号码")
    amount: Optional[float] = Field(default=None, ge=0, description="金额")
    expense_date: Optional[datetime] = None
    category: Optional[str] = Field(
        default=None, pattern=r"^(transport|hotel|dining|office|other)$"
    )
    exclude_ticket_id: Optional[str] = Field(
        default=None, description="编辑场景排除自身票据 ID"
    )
```

- [ ] **Step 2: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/schemas/ticket.py
git commit -m "feat(backend): 票据数据校验模型"
```

---

## Task 7: 票据 — Service（CRUD + 状态机）

**Files:**
- Create: `backend/app/services/ticket.py`

- [ ] **Step 1: 写票据 Service**

Create `backend/app/services/ticket.py`:

```python
"""
票据业务逻辑
对应 FOUNDATION.md §2 状态机、§4.1 删除规则
"""
import json
import logging
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreateRequest, TicketUpdateRequest
from app.schemas.enums import (
    TICKET_STATUS_NAMES,
    VALID_STATUS_TRANSITIONS,
    TICKET_STATUS_NO_RECEIPT,
)
from app.services.duplicate import DuplicateCheckService

logger = logging.getLogger(__name__)


def _ticket_to_dict(t: Ticket) -> dict:
    """票据模型转响应字典"""
    # image_paths 存储为 JSON 字符串，解析为列表
    if t.image_paths:
        try:
            images = json.loads(t.image_paths)
        except (json.JSONDecodeError, TypeError):
            images = []
    else:
        images = []

    return {
        "id": str(t.id),
        "entity_id": str(t.entity_id) if t.entity_id else None,
        "trip_id": str(t.trip_id) if t.trip_id else None,
        "invoice_number": t.invoice_number,
        "amount": float(t.amount) if t.amount else 0,
        "original_amount": float(t.original_amount) if t.original_amount else None,
        "expense_date": t.expense_date.isoformat() if t.expense_date else None,
        "merchant_name": t.merchant_name,
        "category": t.category,
        "status": t.status,
        "status_name": TICKET_STATUS_NAMES.get(t.status, "未知"),
        "image_paths": images,
        "notes": t.notes,
        "source_record_id": str(t.source_record_id) if t.source_record_id else None,
        "is_anomalous": t.is_anomalous,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    }


class TicketService:
    """票据服务"""

    @staticmethod
    async def list_tickets(
        db: AsyncSession,
        user_id: str,
        entity_id: str = None,
        status_filter: int = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        """分页查询票据列表"""
        query = (
            select(Ticket)
            .where(Ticket.user_id == user_id)
            .where(Ticket.is_deleted == 0)
        )
        if entity_id:
            query = query.where(Ticket.entity_id == entity_id)
        if status_filter is not None:
            query = query.where(Ticket.status == status_filter)

        # 总数
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        # 分页
        query = query.order_by(Ticket.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        tickets = list(result.scalars().all())

        return {
            "items": [_ticket_to_dict(t) for t in tickets],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    async def get_ticket(db: AsyncSession, ticket_id: str, user_id: str):
        """获取单张票据"""
        result = await db.execute(
            select(Ticket)
            .where(Ticket.id == ticket_id)
            .where(Ticket.user_id == user_id)
            .where(Ticket.is_deleted == 0)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def create_ticket(
        db: AsyncSession, user_id: str, req: TicketCreateRequest
    ) -> Ticket:
        """创建票据"""
        # 校验报销主体归属（防止伪造 entity_id 写入他人数据）
        from app.services.entity import EntityService
        entity = await EntityService.get_entity(db, req.entity_id, user_id)
        if not entity:
            raise ValueError("报销主体不存在或无权访问")

        ticket = Ticket(
            user_id=user_id,
            entity_id=req.entity_id,
            trip_id=req.trip_id,
            invoice_number=req.invoice_number,
            amount=req.amount,
            expense_date=req.expense_date,
            merchant_name=req.merchant_name,
            category=req.category,
            status=req.status,
            image_paths=json.dumps(req.image_paths) if req.image_paths else None,
            notes=req.notes,
            is_anomalous=0,
        )
        db.add(ticket)
        await db.flush()
        logger.info(f"用户 {user_id} 创建票据: {ticket.id}")
        return ticket

    @staticmethod
    async def update_ticket(
        db: AsyncSession, ticket_id: str, user_id: str, req: TicketUpdateRequest
    ):
        """更新票据"""
        ticket = await TicketService.get_ticket(db, ticket_id, user_id)
        if not ticket:
            return None

        if req.invoice_number is not None:
            ticket.invoice_number = req.invoice_number
        if req.amount is not None:
            ticket.amount = req.amount
        if req.expense_date is not None:
            ticket.expense_date = req.expense_date
        if req.merchant_name is not None:
            ticket.merchant_name = req.merchant_name
        if req.category is not None:
            ticket.category = req.category
        if req.notes is not None:
            ticket.notes = req.notes
        if req.trip_id is not None:
            ticket.trip_id = req.trip_id
        await db.flush()
        return ticket

    @staticmethod
    async def change_status(
        db: AsyncSession, ticket_id: str, user_id: str, action: str
    ):
        """
        状态变更（FOUNDATION.md §2.2）
        校验转换路径合法性
        """
        ticket = await TicketService.get_ticket(db, ticket_id, user_id)
        if not ticket:
            return None, "票据不存在"

        key = (ticket.status, action)
        if key not in VALID_STATUS_TRANSITIONS:
            return None, f"不允许的操作：{action}（当前状态: {TICKET_STATUS_NAMES.get(ticket.status)}）"

        new_status = VALID_STATUS_TRANSITIONS[key]
        old_status = ticket.status
        ticket.status = new_status
        ticket.status_changed_at = datetime.now()

        # 导出时记录导出时间
        if action == "export":
            ticket.exported_at = datetime.now()
        # 撤回到未报销时保留 exported_at（FOUNDATION.md：回退时保留"曾导出过"）
        # 作废时重置 exported_at
        if action == "void":
            ticket.exported_at = None

        await db.flush()
        logger.info(f"票据 {ticket_id} 状态变更: {old_status} → {new_status}")
        return ticket, None

    @staticmethod
    async def delete_ticket(db: AsyncSession, ticket_id: str, user_id: str) -> bool:
        """
        删除票据（软删除）
        FOUNDATION.md §4.1：发票号码进查重黑名单（1年）
        """
        ticket = await TicketService.get_ticket(db, ticket_id, user_id)
        if not ticket:
            return False

        # 如果有发票号码，加入查重黑名单
        if ticket.invoice_number:
            await DuplicateCheckService.add_to_blacklist(
                db, user_id, ticket.invoice_number, str(ticket.id)
            )

        ticket.is_deleted = 1
        await db.flush()
        logger.info(f"用户 {user_id} 删除票据: {ticket_id}")
        return True

    @staticmethod
    async def get_dashboard_summary(
        db: AsyncSession, user_id: str, entity_id: str = None
    ) -> dict:
        """
        首页看板汇总（FOUNDATION.md §2.3 金额等式）
        返回各状态的金额合计
        """
        query = (
            select(Ticket.status, func.sum(Ticket.amount))
            .where(Ticket.user_id == user_id)
            .where(Ticket.is_deleted == 0)
            .where(Ticket.status != TICKET_STATUS_NO_RECEIPT)  # 无票不参与统计
            .group_by(Ticket.status)
        )
        if entity_id:
            query = query.where(Ticket.entity_id == entity_id)

        result = await db.execute(query)
        status_sums = {row[0]: float(row[1] or 0) for row in result}

        return {
            "unreimbursed": status_sums.get(0, 0),       # 未报销
            "exported": status_sums.get(1, 0),           # 已导出
            "reimbursed": status_sums.get(2, 0),         # 已报销
            "voided": status_sums.get(3, 0),             # 已作废
            "pending_receipt": status_sums.get(4, 0),    # 待补票
            "pending_confirm": status_sums.get(5, 0),    # 待确认
            "total": sum(status_sums.values()),
        }
```

- [ ] **Step 2: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/services/ticket.py
git commit -m "feat(backend): 票据 service 层含状态机与看板汇总"
```

---

## Task 8: 票据 — 路由 + 注册

**Files:**
- Create: `backend/app/routes/ticket.py`
- Modify: `backend/app/main.py`

- [ ] **Step 1: 写票据路由**

Create `backend/app/routes/ticket.py`:

```python
"""
票据路由

⚠️ 路由注册顺序约束：
固定路径（/check-duplicate 等）必须注册在 /{ticket_id} 之前，
否则 FastAPI 会把 "check-duplicate" 当作 ticket_id 匹配。
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.schemas.ticket import (
    TicketCreateRequest,
    TicketUpdateRequest,
    TicketStatusChangeRequest,
    DuplicateCheckRequest,
)
from app.schemas.response import ResponseBase
from app.services.ticket import TicketService, _ticket_to_dict
from app.utils.security import get_current_user
from app.utils.response import success

router = APIRouter(prefix="/api/v1/tickets", tags=["票据管理"])


# ==================== 固定路径（必须在 /{ticket_id} 之前） ====================

@router.get("", summary="分页查询票据列表", response_model=ResponseBase)
async def list_tickets(
    entity_id: str = Query(None, description="按报销主体筛选"),
    status_filter: int = Query(None, alias="status", ge=0, le=6, description="按状态筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """分页查询票据"""
    result = await TicketService.list_tickets(
        db, current_user["user_id"], entity_id, status_filter, page, page_size
    )
    return success(data=result)


@router.get("/summary", summary="首页看板汇总", response_model=ResponseBase)
async def get_summary(
    entity_id: str = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取各状态金额汇总"""
    summary = await TicketService.get_dashboard_summary(
        db, current_user["user_id"], entity_id
    )
    return success(data=summary)


@router.post("", summary="创建票据", response_model=ResponseBase, status_code=201)
async def create_ticket(
    req: TicketCreateRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建票据"""
    try:
        ticket = await TicketService.create_ticket(db, current_user["user_id"], req)
    except ValueError as e:
        # entity_id 归属校验失败 → 400（而不是 500）
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return success(data=_ticket_to_dict(ticket), msg="创建成功")


@router.post("/check-duplicate", summary="查重校验", response_model=ResponseBase)
async def check_duplicate(
    req: DuplicateCheckRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    创建票据前查重校验（精确/疑似/黑名单三级）
    使用独立的 DuplicateCheckRequest 入参（所有字段可选，避免 entity_id 必填导致 422）
    """
    from app.services.duplicate import DuplicateCheckService
    result = await DuplicateCheckService.full_check(
        db,
        current_user["user_id"],
        invoice_number=req.invoice_number,
        amount=req.amount,
        expense_date=req.expense_date,
        category=req.category,
        exclude_ticket_id=req.exclude_ticket_id,
    )
    return success(data=result)


# ==================== 动态路径 /{ticket_id}（放在最后） ====================

@router.get("/{ticket_id}", summary="获取票据详情", response_model=ResponseBase)
async def get_ticket(
    ticket_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取单张票据详情"""
    ticket = await TicketService.get_ticket(db, ticket_id, current_user["user_id"])
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="票据不存在")
    return success(data=_ticket_to_dict(ticket))


@router.put("/{ticket_id}", summary="更新票据", response_model=ResponseBase)
async def update_ticket(
    ticket_id: str,
    req: TicketUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新票据信息"""
    ticket = await TicketService.update_ticket(
        db, ticket_id, current_user["user_id"], req
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="票据不存在")
    return success(data=_ticket_to_dict(ticket), msg="更新成功")


@router.post("/{ticket_id}/status", summary="变更票据状态", response_model=ResponseBase)
async def change_status(
    ticket_id: str,
    req: TicketStatusChangeRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """变更票据状态（状态机校验）"""
    ticket, error_msg = await TicketService.change_status(
        db, ticket_id, current_user["user_id"], req.action
    )
    if error_msg:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=error_msg)
    return success(data=_ticket_to_dict(ticket), msg="状态变更成功")


@router.delete("/{ticket_id}", summary="删除票据", response_model=ResponseBase)
async def delete_ticket(
    ticket_id: str,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除票据（发票号进黑名单）"""
    deleted = await TicketService.delete_ticket(db, ticket_id, current_user["user_id"])
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="票据不存在")
    return success(msg="删除成功")
```

- [ ] **Step 2: 在 main.py 注册 ticket 路由**

Modify `backend/app/main.py` line 22:

```python
from app.routes import auth, entity, ticket
```

And after `app.include_router(entity.router)` add:

```python
app.include_router(ticket.router)
```

- [ ] **Step 3: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/routes/ticket.py app/main.py
git commit -m "feat(backend): 票据路由 + 看板汇总接口"
```

---

## Task 9: 票据模块测试

**Files:**
- Create: `backend/tests/test_ticket.py`

- [ ] **Step 1: 写票据测试**

Create `backend/tests/test_ticket.py`:

```python
"""票据模块测试"""
import pytest


async def _create_entity(auth_client, name="测试主体"):
    """辅助：创建报销主体"""
    resp = await auth_client.post(
        "/api/v1/entities",
        json={"name": name, "entity_type": "personal"},
    )
    return resp.json()["data"]["id"]


async def _create_ticket(auth_client, entity_id, **overrides):
    """辅助：创建票据"""
    payload = {
        "entity_id": entity_id,
        "amount": 100.00,
        "expense_date": "2026-06-01T12:00:00",
        "category": "dining",
        "status": 0,
    }
    payload.update(overrides)
    resp = await auth_client.post("/api/v1/tickets", json=payload)
    return resp.json()["data"]


@pytest.mark.asyncio
async def test_create_ticket(auth_client):
    """测试创建票据"""
    entity_id = await _create_entity(auth_client)
    data = await _create_ticket(auth_client, entity_id, amount=88.50)
    assert data["amount"] == 88.50
    assert data["status"] == 0
    assert data["status_name"] == "未报销"


@pytest.mark.asyncio
async def test_create_ticket_invalid_amount(auth_client):
    """测试非法金额"""
    entity_id = await _create_entity(auth_client)
    resp = await auth_client.post(
        "/api/v1/tickets",
        json={
            "entity_id": entity_id,
            "amount": -1,
            "expense_date": "2026-06-01T12:00:00",
        },
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_list_tickets_pagination(auth_client):
    """测试分页查询"""
    entity_id = await _create_entity(auth_client)
    await _create_ticket(auth_client, entity_id)
    await _create_ticket(auth_client, entity_id)

    resp = await auth_client.get("/api/v1/tickets?page=1&page_size=10")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["total"] >= 2
    assert len(data["items"]) >= 2


@pytest.mark.asyncio
async def test_get_ticket_detail(auth_client):
    """测试获取详情"""
    entity_id = await _create_entity(auth_client)
    ticket = await _create_ticket(auth_client, entity_id)
    resp = await auth_client.get(f"/api/v1/tickets/{ticket['id']}")
    assert resp.status_code == 200
    assert resp.json()["data"]["id"] == ticket["id"]


@pytest.mark.asyncio
async def test_update_ticket(auth_client):
    """测试更新票据"""
    entity_id = await _create_entity(auth_client)
    ticket = await _create_ticket(auth_client, entity_id)
    resp = await auth_client.put(
        f"/api/v1/tickets/{ticket['id']}",
        json={"amount": 200.00, "notes": "更新备注"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["amount"] == 200.00
    assert resp.json()["data"]["notes"] == "更新备注"


@pytest.mark.asyncio
async def test_status_transition_valid(auth_client):
    """测试合法状态转换：未报销 → 已导出"""
    entity_id = await _create_entity(auth_client)
    ticket = await _create_ticket(auth_client, entity_id)
    resp = await auth_client.post(
        f"/api/v1/tickets/{ticket['id']}/status",
        json={"action": "export"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == 1  # exported


@pytest.mark.asyncio
async def test_status_transition_invalid(auth_client):
    """测试非法状态转换：无票 → 已作废（不允许）"""
    entity_id = await _create_entity(auth_client)
    ticket = await _create_ticket(auth_client, entity_id, status=6)  # noReceipt
    resp = await auth_client.post(
        f"/api/v1/tickets/{ticket['id']}/status",
        json={"action": "void"},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_delete_ticket(auth_client):
    """测试删除票据"""
    entity_id = await _create_entity(auth_client)
    ticket = await _create_ticket(auth_client, entity_id, invoice_number="INV001")
    resp = await auth_client.delete(f"/api/v1/tickets/{ticket['id']}")
    assert resp.status_code == 200
    # 再查应该 404
    resp = await auth_client.get(f"/api/v1/tickets/{ticket['id']}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_dashboard_summary(auth_client):
    """测试看板汇总"""
    entity_id = await _create_entity(auth_client)
    await _create_ticket(auth_client, entity_id, amount=100)
    await _create_ticket(auth_client, entity_id, amount=200)
    resp = await auth_client.get("/api/v1/tickets/summary")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["unreimbursed"] == 300.0
    assert data["total"] == 300.0
```

- [ ] **Step 2: 运行测试**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -m pytest tests/test_ticket.py -v
```
Expected: 9 passed

- [ ] **Step 3: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add tests/test_ticket.py
git commit -m "test(backend): 票据模块 CRUD + 状态机测试"
```

---

## Task 10: 查重服务

**Files:**
- Create: `backend/app/services/duplicate.py`

- [ ] **Step 1: 写查重服务**

Create `backend/app/services/duplicate.py`:

```python
"""
查重服务
对应 FOUNDATION.md §5 查重规则
- 精确查重：发票号码完全匹配 → 拦截
- 疑似查重：金额 + 日期 + 类别三要素匹配 → 警告
- 黑名单：已删除发票号 1 年内 → 提示
"""
import logging
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.ticket import Ticket
from app.models.duplicate_blacklist import DuplicateBlacklist

logger = logging.getLogger(__name__)

# 黑名单保留天数
BLACKLIST_RETENTION_DAYS = 365


class DuplicateCheckService:
    """查重服务"""

    @staticmethod
    async def check_exact(
        db: AsyncSession, user_id: str, invoice_number: str,
        exclude_ticket_id: str = None,
    ) -> Ticket | None:
        """
        精确查重：发票号码在当前用户所有票据中是否已存在
        跨报销主体查重（FOUNDATION.md §5）
        exclude_ticket_id：编辑场景排除自身票据，避免命中自己
        """
        if not invoice_number:
            return None
        query = (
            select(Ticket)
            .where(Ticket.user_id == user_id)
            .where(Ticket.invoice_number == invoice_number)
            .where(Ticket.is_deleted == 0)
        )
        if exclude_ticket_id:
            query = query.where(Ticket.id != exclude_ticket_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def check_suspected(
        db: AsyncSession,
        user_id: str,
        amount: float,
        expense_date: datetime,
        category: str,
    ) -> list[Ticket]:
        """
        疑似查重：金额 + 开票日期 + 消费类型三要素完全匹配
        不含发票号（发票号不同但三要素相同视为疑似）
        """
        # 按日期范围查（当天）
        day_start = expense_date.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)

        result = await db.execute(
            select(Ticket)
            .where(Ticket.user_id == user_id)
            .where(Ticket.amount == amount)
            .where(Ticket.category == category)
            .where(Ticket.expense_date >= day_start)
            .where(Ticket.expense_date < day_end)
            .where(Ticket.is_deleted == 0)
        )
        return list(result.scalars().all())

    @staticmethod
    async def check_blacklist(
        db: AsyncSession, user_id: str, invoice_number: str
    ) -> DuplicateBlacklist | None:
        """检查发票号是否在查重黑名单中"""
        if not invoice_number:
            return None
        result = await db.execute(
            select(DuplicateBlacklist)
            .where(DuplicateBlacklist.user_id == user_id)
            .where(DuplicateBlacklist.invoice_number == invoice_number)
            .where(DuplicateBlacklist.is_deleted == 0)
            .where(DuplicateBlacklist.expires_at > datetime.now())
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def full_check(
        db: AsyncSession,
        user_id: str,
        invoice_number: str = None,
        amount: float = None,
        expense_date: datetime = None,
        category: str = None,
        exclude_ticket_id: str = None,
    ) -> dict:
        """
        完整查重（创建/编辑票据时调用）
        exclude_ticket_id 用于编辑场景，避免命中自身票据
        返回：
        {
            "blocked": bool,       # 是否拦截（精确查重命中）
            "warning": bool,       # 是否警告（疑似/黑名单命中）
            "type": str,           # "exact" / "suspected" / "blacklist" / None
            "message": str,        # 提示信息
            "existing_ticket_id": str | None,
        }
        """
        # 1. 精确查重（最高优先级，拦截）
        if invoice_number:
            exact = await DuplicateCheckService.check_exact(
                db, user_id, invoice_number, exclude_ticket_id
            )
            if exact:
                return {
                    "blocked": True,
                    "warning": True,
                    "type": "exact",
                    "message": f"发票号码已存在（不可重复录入）",
                    "existing_ticket_id": str(exact.id),
                }

            # 2. 黑名单查重（警告）
            blacklist = await DuplicateCheckService.check_blacklist(
                db, user_id, invoice_number
            )
            if blacklist:
                deleted_date = blacklist.created_at.strftime("%m月%d日") if blacklist.created_at else ""
                return {
                    "blocked": False,
                    "warning": True,
                    "type": "blacklist",
                    "message": f"该发票号曾存在于记录中（{deleted_date}删除），确认重新录入？",
                    "existing_ticket_id": None,
                }

        # 3. 疑似查重（警告）
        if amount and expense_date and category:
            suspected = await DuplicateCheckService.check_suspected(
                db, user_id, amount, expense_date, category
            )
            if suspected:
                return {
                    "blocked": False,
                    "warning": True,
                    "type": "suspected",
                    "message": "疑似重复发票（金额、日期、类别均匹配），仍要录入？",
                    "existing_ticket_id": str(suspected[0].id),
                }

        # 无重复
        return {
            "blocked": False,
            "warning": False,
            "type": None,
            "message": "",
            "existing_ticket_id": None,
        }

    @staticmethod
    async def add_to_blacklist(
        db: AsyncSession,
        user_id: str,
        invoice_number: str,
        source_ticket_id: str = None,
    ) -> DuplicateBlacklist:
        """删除票据时将发票号加入黑名单（1年过期）"""
        entry = DuplicateBlacklist(
            user_id=user_id,
            invoice_number=invoice_number,
            source_ticket_id=source_ticket_id,
            expires_at=datetime.now() + timedelta(days=BLACKLIST_RETENTION_DAYS),
        )
        db.add(entry)
        await db.flush()
        logger.info(f"发票号 {invoice_number} 已加入查重黑名单")
        return entry
```

- [ ] **Step 2: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/services/duplicate.py
git commit -m "feat(backend): 查重服务（精确/疑似/黑名单三级）"
```

---

## Task 11: 查重接口 + 测试

**Files:**
- Modify: `backend/app/routes/ticket.py` (添加查重接口)
- Create: `backend/tests/test_duplicate.py`

- [ ] **Step 1: 确认查重接口已就绪（Task 8 已定义）**

Task 8 的 `routes/ticket.py` 已包含 `POST /check-duplicate` 接口，使用独立的 `DuplicateCheckRequest`（所有字段 Optional，含 `exclude_ticket_id`）做入参校验，并保证路由顺序在 `/{ticket_id}` 之前。

> ⚠️ 不再复用 `TicketCreateRequest`：之前复用导致查重测试因 `entity_id` / `amount` / `expense_date` 必填而全部 422。改用 `DuplicateCheckRequest` 后，测试只需传实际查重字段。

本 Task 只需补充查重测试。

- [ ] **Step 2: 写查重测试**

Create `backend/tests/test_duplicate.py`:

```python
"""查重模块测试"""
import pytest
from datetime import datetime


async def _setup(auth_client):
    """辅助：创建主体 + 票据"""
    entity_resp = await auth_client.post(
        "/api/v1/entities", json={"name": "测试"}
    )
    entity_id = entity_resp.json()["data"]["id"]
    ticket_resp = await auth_client.post(
        "/api/v1/tickets",
        json={
            "entity_id": entity_id,
            "invoice_number": "INV12345",
            "amount": 99.50,
            "expense_date": "2026-06-01T12:00:00",
            "category": "dining",
        },
    )
    return entity_id, ticket_resp.json()["data"]["id"]


@pytest.mark.asyncio
async def test_exact_duplicate_blocked(auth_client):
    """测试精确查重拦截"""
    await _setup(auth_client)
    resp = await auth_client.post(
        "/api/v1/tickets/check-duplicate",
        json={"invoice_number": "INV12345"},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["blocked"] is True
    assert data["type"] == "exact"


@pytest.mark.asyncio
async def test_suspected_duplicate_warning(auth_client):
    """测试疑似查重警告（同金额+日期+类别，不同发票号）"""
    await _setup(auth_client)
    resp = await auth_client.post(
        "/api/v1/tickets/check-duplicate",
        json={
            "invoice_number": "DIFFERENT_NUMBER",
            "amount": 99.50,
            "expense_date": "2026-06-01T12:00:00",
            "category": "dining",
        },
    )
    data = resp.json()["data"]
    assert data["blocked"] is False
    assert data["warning"] is True
    assert data["type"] == "suspected"


@pytest.mark.asyncio
async def test_no_duplicate(auth_client):
    """测试无重复"""
    await _setup(auth_client)
    resp = await auth_client.post(
        "/api/v1/tickets/check-duplicate",
        json={
            "invoice_number": "UNIQUE999",
            "amount": 500.00,
            "expense_date": "2026-07-01T12:00:00",
            "category": "transport",
        },
    )
    data = resp.json()["data"]
    assert data["blocked"] is False
    assert data["warning"] is False
    assert data["type"] is None


@pytest.mark.asyncio
async def test_blacklist_after_delete(auth_client):
    """测试删除后进黑名单"""
    entity_id, ticket_id = await _setup(auth_client)
    # 删除票据
    await auth_client.delete(f"/api/v1/tickets/{ticket_id}")
    # 查重应命中黑名单
    resp = await auth_client.post(
        "/api/v1/tickets/check-duplicate",
        json={"invoice_number": "INV12345"},
    )
    data = resp.json()["data"]
    assert data["type"] == "blacklist"
    assert data["blocked"] is False  # 黑名单只警告不拦截
```

- [ ] **Step 3: 运行测试**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -m pytest tests/test_duplicate.py -v
```
Expected: 4 passed

- [ ] **Step 4: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/routes/ticket.py tests/test_duplicate.py
git commit -m "feat(backend): 查重接口 + 三级查重测试"
```

---

## Task 12: 文件上传 — Schema + 路由 + 测试

**Files:**
- Create: `backend/app/schemas/file.py`
- Create: `backend/app/routes/file.py`
- Modify: `backend/app/main.py` (注册路由)
- Create: `backend/tests/test_file_upload.py`

- [ ] **Step 1: 写文件上传 Schema**

Create `backend/app/schemas/file.py`:

```python
"""文件上传校验模型"""
from pydantic import BaseModel, Field


class FileUploadResponse(BaseModel):
    """文件上传响应"""
    url: str = Field(..., description="文件访问URL")
    filename: str = Field(..., description="原始文件名")
    size: int = Field(..., description="文件大小（字节）")
    content_type: str = Field(..., description="文件MIME类型")
```

- [ ] **Step 2: 写文件上传路由**

Create `backend/app/routes/file.py`:

```python
"""
文件上传路由
支持发票图片上传，双模式存储（本地/OSS）
"""
import os
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from app.schemas.response import ResponseBase
from app.services.entity import EntityService  # noqa: F401 (预留引用)
from app.utils.security import get_current_user
from app.utils.file_storage import file_storage
from app.config.settings import settings
from app.utils.response import success

router = APIRouter(prefix="/api/v1/files", tags=["文件管理"])

# 允许的图片类型
ALLOWED_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/heic",
    "image/heif",
    "application/octet-stream",  # 部分 iOS 设备 HEIC 会被识别为此类型
}


@router.post(
    "/upload",
    summary="上传文件（发票图片）",
    response_model=ResponseBase,
)
async def upload_file(
    file: UploadFile = File(..., description="要上传的文件"),
    directory: str = "receipts",
    current_user: dict = Depends(get_current_user),
):
    """
    上传文件到本地存储或阿里云 OSS
    - 支持 jpg/png/heic 格式
    - 最大 10MB
    """
    # 校验文件类型
    if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
        # 检查扩展名作为后备
        ext = os.path.splitext(file.filename or "")[1].lower()
        if ext not in (".jpg", ".jpeg", ".png", ".heic"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"不支持的文件类型: {file.content_type}",
            )

    # 读取文件内容并校验大小
    content = await file.read()
    if len(content) > settings.OSS_UPLOAD_MAX_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件大小超过限制（{settings.OSS_UPLOAD_MAX_SIZE // 1024 // 1024}MB）",
        )

    # 重置文件指针（因为已经 read 过了）
    await file.seek(0)

    # 保存
    url = await file_storage.save(file, directory)

    return success(
        data={
            "url": url,
            "filename": file.filename,
            "size": len(content),
            "content_type": file.content_type or "application/octet-stream",
        },
        msg="上传成功",
    )
```

- [ ] **Step 3: 在 main.py 注册文件路由**

Modify `backend/app/main.py` line 22:

```python
from app.routes import auth, entity, ticket, file
```

And add after `app.include_router(ticket.router)`:

```python
app.include_router(file.router)
```

- [ ] **Step 4: 写文件上传测试**

Create `backend/tests/test_file_upload.py`:

```python
"""文件上传测试"""
import io
import pytest


@pytest.mark.asyncio
async def test_upload_jpeg(auth_client):
    """测试上传 JPEG 图片"""
    # 构造一个假的 JPEG 文件头
    fake_jpeg = io.BytesIO(b"\xff\xd8\xff\xe0" + b"\x00" * 100)
    resp = await auth_client.post(
        "/api/v1/files/upload",
        files={"file": ("test.jpg", fake_jpeg, "image/jpeg")},
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert "url" in data
    assert data["url"].startswith("/uploads/receipts/")
    assert data["filename"] == "test.jpg"


@pytest.mark.asyncio
async def test_upload_png(auth_client):
    """测试上传 PNG"""
    fake_png = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 50)
    resp = await auth_client.post(
        "/api/v1/files/upload",
        files={"file": ("img.png", fake_png, "image/png")},
    )
    assert resp.status_code == 200
    assert "/uploads/" in resp.json()["data"]["url"]


@pytest.mark.asyncio
async def test_upload_invalid_type(auth_client):
    """测试上传非法文件类型"""
    fake_txt = io.BytesIO(b"hello world")
    resp = await auth_client.post(
        "/api/v1/files/upload",
        files={"file": ("doc.txt", fake_txt, "text/plain")},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_upload_requires_auth(client):
    """测试未认证上传"""
    fake = io.BytesIO(b"\x00" * 10)
    resp = await client.post(
        "/api/v1/files/upload",
        files={"file": ("test.jpg", fake, "image/jpeg")},
    )
    assert resp.status_code in (401, 403)
```

- [ ] **Step 5: 运行测试**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -m pytest tests/test_file_upload.py -v
```
Expected: 4 passed

- [ ] **Step 6: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/schemas/file.py app/routes/file.py app/main.py tests/test_file_upload.py
git commit -m "feat(backend): 文件上传接口（双模式存储）+ 测试"
```

---

## Task 13: 全量测试 + 修复模型注释

**Files:**
- Modify: `backend/app/models/ticket.py` (更新 status 注释)
- Run: 全量测试

- [ ] **Step 1: 更新 ticket 模型 status 注释**

Modify `backend/app/models/ticket.py` line 27, 将：

```python
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="状态：0待报销 1报销中 2已报销 3被拒")
```

改为：

```python
    status: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="状态：0未报销 1已导出 2已报销 3已作废 4待补票 5待确认 6无票")
```

- [ ] **Step 2: 运行全量测试**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -m pytest tests/ -v --tb=short
```
Expected: All tests pass (health 2 + auth 6 + entity 6 + ticket 9 + duplicate 4 + file 4 = 31 tests)

- [ ] **Step 3: 检查 Swagger 文档可用**

Run:
```bash
cd /Users/jjz/Desktop/发票报销/backend && python -c "
from app.main import app
from fastapi.testclient import TestClient
client = TestClient(app)
resp = client.get('/docs')
print(f'Swagger status: {resp.status_code}')
resp = client.get('/openapi.json')
print(f'OpenAPI routes: {len(resp.json()[\"paths\"])}')
"
```
Expected: Swagger 200, OpenAPI routes >= 15

- [ ] **Step 4: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add app/models/ticket.py
git commit -m "fix(backend): 票据状态字段注释对齐7态规范"
```

---

## Task 14: 更新项目文档

**Files:**
- Modify: `backend/README.md`

- [ ] **Step 1: 更新 README API 概览表**

在 `backend/README.md` 的 API 概览部分，在认证模块表格下方添加：

```markdown
### 报销主体模块 `/api/v1/entities`

| 方法 | 路径 | 说明 | 认证 |
|---|---|---|---|
| GET | /api/v1/entities | 获取主体列表 | 是 |
| POST | /api/v1/entities | 创建主体 | 是 |
| PUT | /api/v1/entities/{id} | 更新主体 | 是 |
| DELETE | /api/v1/entities/{id} | 删除主体（级联规则） | 是 |

### 票据模块 `/api/v1/tickets`

| 方法 | 路径 | 说明 | 认证 |
|---|---|---|---|
| GET | /api/v1/tickets | 分页查询票据 | 是 |
| GET | /api/v1/tickets/summary | 看板汇总 | 是 |
| GET | /api/v1/tickets/{id} | 票据详情 | 是 |
| POST | /api/v1/tickets | 创建票据 | 是 |
| POST | /api/v1/tickets/check-duplicate | 查重校验 | 是 |
| PUT | /api/v1/tickets/{id} | 更新票据 | 是 |
| POST | /api/v1/tickets/{id}/status | 变更状态 | 是 |
| DELETE | /api/v1/tickets/{id} | 删除票据 | 是 |

### 文件模块 `/api/v1/files`

| 方法 | 路径 | 说明 | 认证 |
|---|---|---|---|
| POST | /api/v1/files/upload | 上传发票图片 | 是 |
```

- [ ] **Step 2: Commit**

```bash
cd /Users/jjz/Desktop/发票报销/backend
git add README.md
git commit -m "docs(backend): 更新 API 文档补充业务模块"
```

---

## Self-Review Checklist

### Spec 覆盖

- [x] FOUNDATION.md §2.1 七种状态 → Task 1 enums.py
- [x] FOUNDATION.md §2.2 状态转换（含无票→待补票）→ Task 1 VALID_STATUS_TRANSITIONS + Task 7 change_status
- [x] FOUNDATION.md §2.3 金额等式 → Task 7 get_dashboard_summary
- [x] FOUNDATION.md §3.1 Ticket 模型字段（sourceRecordId + isAnomalous）→ 已有 + Task 0 拆分
- [x] FOUNDATION.md §3.3 报销主体 → Task 4-5
- [x] FOUNDATION.md §4.1 票据删除 + 黑名单 → Task 7 delete_ticket + Task 10
- [x] FOUNDATION.md §4.3 主体删除规则（含 Ticket 级联）→ Task 4 check_can_delete + delete_entity
- [x] FOUNDATION.md §5 查重三级 → Task 10-11
- [x] 文件上传双模式 → Task 12
- [x] JWT 认证 → 已有 + Task 3 测试

### 已修复的审查问题

| 问题 | 修复方式 |
|---|---|
| 🔴 路由顺序冲突（check-duplicate 被 /{ticket_id} 吞掉）| Task 8 路由文件重写，固定路径全部在动态路径前注册 |
| 🔴 模型导入路径混乱（4 个类挤在 ticket.py）| Task 0 拆分为 4 个独立文件 + `__init__.py` 统一导出 |
| 🔴 check-duplicate 复用 TicketCreateRequest 导致查重测试全 422 | Task 6 新增 `DuplicateCheckRequest`（字段全 Optional），Task 8 路由改用该 Schema |
| 🔴 event_loop fixture 在 pytest-asyncio 0.25+ 废弃 | Task 2 删除 event_loop fixture，新增 `pytest.ini` 配置 `asyncio_mode=auto` |
| 🔴 EntityResponse 类型不一致（is_default: int、entity_type: str 必填，模型却是 Boolean/可空）| Task 4 改为 `is_default: bool`、`entity_type: str \| None`，与模型对齐 |
| 🔴 delete_entity 级联 Trip 软删除缺 `is_deleted==0` 过滤 | Task 4 delete_entity 的 Trip update 加 `.where(is_deleted == 0)` |
| 🟡 级联删除票据时发票号没进黑名单 | Task 4 delete_entity 先收集被删票据的 invoice_number，批量加入 DuplicateBlacklist |
| 🟡 check_exact 没排除自身票据（编辑场景命中自己）| Task 10 check_exact / full_check 加 `exclude_ticket_id` 参数，DuplicateCheckRequest 同名透传 |
| 🟡 create_ticket 没校验 entity_id 归属 | Task 7 create_ticket 先查 entity 是否属于当前用户且未删除，失败抛 ValueError；路由层 400 捕获 |
| 🟡 状态转换缺无票→待补票 | Task 1 补充 `(6, "request_receipt"): 4` |
| 🟡 主体删除只级联 Trip 没处理 Ticket | Task 4 delete_entity 补充 Ticket 软删除 |
| 🟢 conftest 导入不全 | Task 2 导入拆分后的全部模型模块 |
| 🟢 is_default 类型不一致 | Task 0 拆分时改用 `Boolean` 类型；Task 4 create_entity 用 `False` 不是 `0` |
| 🟢 缺 pytest.ini 配置文件 | Task 2 新增 `backend/pytest.ini`（asyncio_mode=auto） |

### 未覆盖（留给后续 Phase）

- Trip 出差管理 CRUD（FOUNDATION.md §3.2）— 留给 Phase 3 后端
- 批量导出（FOUNDATION.md §2.2 export 动作）— 留给 Phase 2b 后端
- 邮箱采集电子发票 — 留给 Phase 6-b
- 云同步（Last-Write-Wins）— 留给 Phase 6-b
- 微信登录实际对接 — 需要微信开放平台账号
