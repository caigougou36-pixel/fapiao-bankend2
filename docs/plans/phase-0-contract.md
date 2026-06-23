# 后端阶段 1 施工契约（冻结）

> 阶段 1 所有 subagent 必读，禁止偏离。如发现契约不可行，必须先回到主会话修订本文档，再继续开发。
> 本文档由阶段 0（`phase-0-spec.md`）落地，**引用权威源而非复述**——代码变更时文档自动指向最新。

**权威源：**
- `Docs/施工图纸.md`（§四 API + §十二 数据格式 + §十三 禁区）
- `Docs/数据库设计.md`（8 表 + 32 DTO + ER + 33 接口）
- `Docs/FOUNDATION.md`（状态机 §2 + 查重规则 §五）
- iOS `DengDengXiaoPiao/Models/Enums.swift`（枚举 rawValue）

---

## 1. API 路径

### Auth（阶段 0 已就位，业务模块不动 auth）
| 方法 | 路径 | 状态 |
|---|---|---|
| POST | /api/v1/auth/sms/send | ✅ |
| POST | /api/v1/auth/login/sms | ✅ |
| POST | /api/v1/auth/register | ✅ 用户名密码注册 |
| POST | /api/v1/auth/login | ✅ 用户名密码登录 |
| GET  | /api/v1/auth/me | ✅ |
| POST | /api/v1/auth/login/wechat | 501 NotImplemented（占位） |
| POST | /api/v1/auth/refresh | ✅ |
| POST | /api/v1/auth/logout | ✅ |

### Entity（阶段 1 批次 A）
| 方法 | 路径 |
|---|---|
| GET    | /api/v1/entities |
| POST   | /api/v1/entities |
| PUT    | /api/v1/entities/{id} |
| DELETE | /api/v1/entities/{id} |
| GET    | /api/v1/entities/{id}/check-delete |

### Ticket（阶段 1 批次 A）
| 方法 | 路径 |
|---|---|
| GET    | /api/v1/tickets |
| POST   | /api/v1/tickets |
| GET    | /api/v1/tickets/{id} |
| PUT    | /api/v1/tickets/{id} |
| DELETE | /api/v1/tickets/{id} |
| PATCH  | /api/v1/tickets/{id}/status |
| PATCH  | /api/v1/tickets/batch-status |
| POST   | /api/v1/tickets/duplicate-check |

### Trip（阶段 1 批次 A）
| 方法 | 路径 |
|---|---|
| GET    | /api/v1/trips |
| POST   | /api/v1/trips |
| GET    | /api/v1/trips/{id} |
| PUT    | /api/v1/trips/{id} |
| DELETE | /api/v1/trips/{id} |
| GET    | /api/v1/trips/{id}/tickets |
| PATCH  | /api/v1/tickets/{id}/link-trip |

### File（阶段 1 批次 A）
| 方法 | 路径 | 说明 |
|---|---|---|
| POST   | /api/v1/files/upload | multipart/form-data，字段 `file`，JPG/PNG/HEIC，≤10MB；返回 `url/id/filename/size/contentType` |
| DELETE | /api/v1/files/{id} | |

> 无单独"绑定票据"接口。绑定关系由 Ticket 的 `images` 字段随创建/更新自然完成。

### Settings（阶段 1 批次 A）
| 方法 | 路径 |
|---|---|
| GET | /api/v1/settings |
| PUT | /api/v1/settings |

> 第一版至少覆盖提醒设置，后续可扩展主题/导出偏好。

### Sync（阶段 1 批次 B）
| 方法 | 路径 |
|---|---|
| GET  | /api/v1/sync/bootstrap |
| GET  | /api/v1/sync/changes?since={cursor} |
| POST | /api/v1/sync/push |

---

## 2. 数据格式约定（摘自 `施工图纸.md §十二`）

| 类型 | 约定 |
|---|---|
| 日期时间 | ISO 8601，带时区（如 `2026-06-23T14:30:00+08:00`） |
| 金额 | 字符串，例如 `"123.45"`（后端 `Decimal(12,2)` 存储） |
| 枚举 | API 用字符串，与 Swift rawValue 一致（详见第 4 节） |
| 空值 | 使用 `null` |
| JSON 命名 | camelCase |
| 分页 | 请求 `page/pageSize`，响应 `total/totalPages`（详见第 3 节） |
| 认证 | `Authorization: Bearer {token}` |
| ID | 前端生成 UUID 作为业务 ID；前后端统一小写存储与比较（CHAR(36)） |

---

## 3. 响应格式（阶段 0c 已落地）

**普通响应 ResponseBase**（`app/schemas/response.py`）：
```json
{ "code": 0, "msg": "操作成功", "data": <Any|null> }
```
- `code`：**0 = 成功**（对齐 iOS `code == 0` 判成功）；非 0 = HTTP 状态码（见第 5 节）。
- `data`：**键恒在**，无数据时为 `null`（iOS 无需判断 data 键是否存在）。
- 工具：`app/utils/response.py` 的 `success(data, msg)` / `error(code, msg)`（走 Pydantic 校验，不裸 dict）。

**分页响应 PageResponse**（camelCase）：
```json
{ "items": [...], "total": 100, "page": 1, "pageSize": 20, "totalPages": 5 }
```
- 字段 camelCase（`pageSize` / `totalPages`）；Python 内部仍可用 snake_case 构造（`populate_by_name=True`）。
- 工具：`success_page(items, total, page, page_size, total_pages)`。

---

## 4. 枚举常量（阶段 0b 已落地）

**存储决策：所有枚举 DB 层统一存字符串（与 iOS rawValue 一致），不做 int 映射。**

| 枚举 | 合法值 | 对齐 |
|---|---|---|
| TicketStatus（7 态） | `unreimbursed` 未报销 / `exported` 已导出 / `reimbursed` 已报销 / `voided` 已作废 / `pendingReceipt` 待补票 / `pendingConfirm` 待确认 / `noReceipt` 无票 | FOUNDATION §2.1 + iOS |
| ExpenseCategory（5 类） | `transport` 交通 / `hotel` 住宿 / `dining` 餐饮 / `office` 办公 / `other` 其他 | FOUNDATION §3.4 + iOS |
| EntityType（2 类） | `personal` 个人 / `company` 公司 | iOS（无 project） |
| TripType（1 类） | `business` 出差 | iOS（仅 business） |

- 校验集：`app/utils/enum_mapping.py` 的 `VALID_TICKET_STATUSES` / `VALID_EXPENSE_CATEGORIES` / `VALID_ENTITY_TYPES` / `VALID_TRIP_TYPES`。
- 校验函数：`validate_ticket_status` / `validate_expense_category` / `validate_entity_type` / `validate_trip_type`，未知值抛 `ValueError`（service 转 `HTTPException(422)`）。

**TicketStatus 状态转换白名单**（FOUNDATION §2.2；reimbursed/voided 非终态可撤回）：

| from → 允许的 to |
|---|
| `unreimbursed` → exported / reimbursed / voided |
| `exported` → reimbursed / unreimbursed / voided |
| `reimbursed` → unreimbursed / voided（非终态） |
| `voided` → unreimbursed（非终态） |
| `pendingReceipt` → unreimbursed / noReceipt / voided |
| `pendingConfirm` → unreimbursed（不可作废） |
| `noReceipt` → unreimbursed / pendingReceipt |

工具：`can_transition(from_status, to_status) -> bool`。

---

## 5. 错误码映射（成功 code=0；错误 code=HTTP 状态码）

| 场景 | HTTP / body code | 说明 |
|---|---|---|
| 成功 | 200 / `code=0` | HTTP 200，body code 恒 0 |
| 参数校验失败 | 422 | Pydantic 校验 / 枚举野值 |
| 未登录 / token 失效 | 401 | 需重新登录或刷新 token |
| 无权限 | 403 | 资源不属于当前用户 |
| 资源不存在 | 404 |  |
| 业务冲突 | 409 | 如发票号查重命中、主体不可删 |
| 服务器错误 | 500 |  |

> 成功：HTTP 200 + body `code=0`。错误：HTTP = 错误码 + body `code` = 同一错误码。iOS 据 body `code == 0` 判成功。

---

## 6. deleted_at 语义（阶段 0a 已落地）

- **业务表**（tickets / trips / reimbursement_entities / duplicate_blacklist）：继承 `SoftDeleteModel`，`deleted_at IS NULL` = 可见，`!= NULL` = 软删除（墓碑）。查询统一用 `app/utils/query.py` 的 `filter_visible(stmt, Model)`。
- **用户/auth 表**（users / sms_codes / user_settings）：继承 `UserBaseModel`，保留 `is_deleted`（auth 模块 19 项安全修复依赖，**不动**）。
- **两套互不交叉**：业务查询只用 `deleted_at`，auth 查询只用 `is_deleted`（禁区第 7 条）。
- 墓碑格式（sync push 携带）：`{type, id, deletedAt}`。
- `duplicate_blacklist` 同时有 `deleted_at`（墓碑）与 `expires_at`（自然过期 1 年）——语义不同，各管一摊；`expires_at NULL` 视为永不过期。

---

## 7. 用户归属过滤

所有业务查询必须 `WHERE user_id = current_user.id`。用 `app/utils/query.py` 的 `require_user_id(current_user) -> str` 提取（current_user 为 None 或无 id 时抛 401）。

---

## 8. ID 策略

UUID 小写 36 字符（CHAR(36)），**前端生成**，后端不自动生成（除非前端未提供）。前后端统一小写存储与比较。

---

## 9. 金额传输

字符串 `"123.45"`（见第 2 节），后端 `Decimal(12,2)` 存储。查重 `find_fuzzy_duplicates` 按 amount Decimal 精确等值匹配。

---

## 10. Service 最小协议（仅 sync 依赖）

各业务模块（ticket / trip / entity / settings）必须提供：
- `list_all_by_user(user_id) -> List[Model]`：供 sync bootstrap / changes 聚合。
- `apply_pushed_change(payload: dict) -> Model`：供 sync push 写入。

各模块内部 create / update / delete 签名自由，不强制统一。

### 查重（ticket 模块强制，FOUNDATION §五）

- `POST /api/v1/tickets` 与 `PUT /api/v1/tickets/{id}` 必须调用 `find_exact_duplicate`（精确）+ `find_fuzzy_duplicates`（疑似），命中则 409。
- **跨主体查重**：两个函数都**不按 entity_id 过滤**——同一发票号在任意主体下只允许一次（FOUNDATION §五核心规则）。
- 黑名单查重：`find_blacklist_match`（发票号在有效期内）。
- 工具：`app/services/duplicate.py`（调用方传 model 类，避免循环依赖）。

### images 字段（Ticket，阶段 1 读写规则）

- JSON schema 对齐 iOS `ReceiptImage`：`{id, remoteURL?, sha256?, uploadStatus, createdAt}`（`localPath` 是前端本地字段，后端不存）。
- **写**：ticket CRUD 写 `images`；`image_paths` 冻结为 legacy 只读（保留兼容）。
- **读**：迁移期双读——优先 `images`，为空 fallback `image_paths`。

---

## 11. AI 施工禁区（完整 14 条）

前 9 条摘自 `施工图纸.md §十三`，第 10-13 条阶段 0 独有，第 14 条本轮强化：

1. 不要让 View 直接调用后端 API（前端禁区）。
2. 不要让 SyncService 绕过 Repository 直接写 SwiftData（前端禁区）。
3. 不要把远端拉取的数据标 dirty（前端禁区）。
4. **不要直接 hard delete 用户删除的数据**（后端业务模块必须 soft delete，写 `deleted_at` 墓碑）。
5. **不要让 `POST /tickets` 绕过查重**（强制调用 `find_exact_duplicate` + `find_fuzzy_duplicates`，**跨主体**）。
6. 不要用两个数组维护图片本地路径和远端 URL 的对应关系（前端禁区；后端用 `tickets.images` JSON 单字段）。
7. **不要同时使用 `is_deleted` 和 `deleted_at` 两套可见性规则**（业务表统一 `deleted_at`，用户表保留 `is_deleted`，互不交叉）。
8. **不要在普通状态接口里随意开放 `exported` 状态转换**（用 `can_transition` 守护，FOUNDATION §2.2 白名单）。
9. 不要把 Loading/Error/Empty 视觉打磨阻塞主链路（前端禁区）。
10. **不要引入 Alembic**（用手工 SQL 迁移 `scripts/migrations/`）。
11. **不要改 auth 模块的 `is_deleted` 依赖**（auth 的 19 项安全修复已依赖它）。
12. **不要在阶段 0 实现业务接口**（6 个业务模块留到阶段 1；阶段 0 只做地基）。
13. **不要修改 iOS 仓库**（本阶段所有改动在 `backend/` 独立 git 仓库）。
14. **不要让枚举 DB 存储 int / 字符串混用**（统一存字符串，与 iOS rawValue 一致，见第 4 节）。

---

## 附：阶段 0 地基产物索引（阶段 1 直接复用）

| 产物 | 位置 | 说明 |
|---|---|---|
| 三层基类 | `app/database/base.py` | BaseModel / SoftDeleteModel / UserBaseModel |
| 4 业务模型 | `app/models/{ticket,trip,reimbursement_entity,duplicate_blacklist}.py` | 均继承 SoftDeleteModel |
| 枚举工具 | `app/utils/enum_mapping.py` | VALID_* + validate_* + can_transition |
| 响应工具 | `app/utils/response.py` + `app/schemas/response.py` | success/error/success_page（code=0） |
| 查询工具 | `app/utils/query.py` | paginate / filter_visible / require_user_id |
| 查重工具 | `app/services/duplicate.py` | 跨主体 exact / fuzzy / blacklist |
| 迁移脚本 | `scripts/migrations/001_sync_fields.sql` + `scripts/init_db.sql` | 旧库迁移 / 新库建表 |
| 测试基建 | `tests/conftest.py` + 42 单测 | 内存 SQLite + AsyncSession |

---

**冻结声明：** 阶段 1 启动后，本文档不再修改。如发现契约不可行，必须先回到主会话修订本文档，再继续开发。
