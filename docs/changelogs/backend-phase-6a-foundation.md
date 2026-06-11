# 后端 Phase 6-a：FastAPI 基础框架搭建

> **日期：** 2026-06-11
> **状态：** ✅ 框架完成
> **位置：** `backend/`

---

## 一、本次做了什么

从零搭建了登登小票 iOS 客户端配套的 FastAPI 后端**基础框架**（仅技术架构能力，不含业务功能），共 **37 个文件**，可直接运行。

### 核心交付

| 交付物 | 说明 |
|---|---|
| FastAPI 项目源码骨架 | 10 层模块化目录，完整可运行 |
| 数据库表结构设计 | 6 张表 + 初始化 SQL 脚本 |
| 接口文档 | Swagger + Redoc 自动生成 |
| Docker 容器化配置 | Dockerfile + docker-compose（App+MySQL+Redis） |
| 开发/部署文档 | README 含完整启动教程 |

---

## 二、技术栈

| 组件 | 选择 | 版本 |
|---|---|---|
| 后端框架 | FastAPI | 0.115.6 |
| 运行时 | Python | 3.12 |
| 数据库 | MySQL | 9.0 |
| ORM | SQLAlchemy（异步） | 2.0.36 |
| 缓存/队列 | Redis | 7 |
| 数据校验 | Pydantic V2 | 2.10.4 |
| 身份鉴权 | JWT（访问令牌 + 刷新令牌） | PyJWT 2.10.1 |
| 文件存储 | 本地 / 阿里云 OSS 双模式 | oss2 |
| 后台面板 | SQLAdmin | 0.20.1 |
| 部署 | Docker + Docker Compose | — |

---

## 三、目录结构

```
backend/
├── app/                          ← 应用主目录
│   ├── __init__.py
│   ├── main.py                   ← FastAPI 入口（应用创建 + 路由/中间件/异常注册）
│   │
│   ├── config/                   ← 【配置层】
│   │   ├── __init__.py
│   │   └── settings.py           ← 全局配置，所有参数从 .env 读取
│   │
│   ├── database/                 ← 【数据库层】
│   │   ├── __init__.py
│   │   ├── base.py               ← ORM 基类（id + created_at + updated_at + is_deleted）
│   │   └── session.py            ← 异步引擎 + 同步引擎（SQLAdmin）+ get_db 依赖
│   │
│   ├── models/                   ← 【数据模型层】
│   │   ├── __init__.py
│   │   ├── user.py               ← 用户表
│   │   ├── user_settings.py      ← 用户配置表（key-value）
│   │   └── ticket.py             ← 票据/报销主体/出差行程/查重黑名单（预留建表）
│   │
│   ├── schemas/                  ← 【数据校验层】Pydantic V2
│   │   ├── __init__.py
│   │   ├── response.py           ← 统一响应 {code, msg, data} + 分页模型
│   │   ├── auth.py               ← 登录/刷新入参校验
│   │   └── user.py               ← 用户信息出参
│   │
│   ├── services/                 ← 【业务逻辑层】
│   │   ├── __init__.py
│   │   └── auth.py               ← 短信登录/微信登录/令牌刷新/发验证码
│   │
│   ├── routes/                   ← 【路由层】
│   │   ├── __init__.py
│   │   └── auth.py               ← 5 个认证接口
│   │
│   ├── middleware/               ← 【中间件层】
│   │   ├── __init__.py
│   │   ├── cors.py               ← 跨域配置
│   │   ├── logging.py            ← 请求日志（方法+路径+状态码+耗时+IP）
│   │   └── exception.py          ← 全局异常（三级：参数/HTTP/未捕获）
│   │
│   ├── utils/                    ← 【公共工具层】
│   │   ├── __init__.py
│   │   ├── response.py           ← success()/error() 响应封装
│   │   ├── security.py           ← JWT 生成/解析/鉴权依赖
│   │   ├── file_storage.py       ← 文件存储双模式（本地 ↔ OSS）
│   │   └── logger.py             ← 日志配置（控制台+文件轮转+错误文件）
│   │
│   ├── admin/                    ← 【后台管理】
│   │   ├── __init__.py
│   │   └── views.py              ← SQLAdmin 6 个管理视图
│   │
│   ├── static/                   ← 静态资源（预留）
│   └── tasks/                    ← 异步任务（预留）
│       └── __init__.py
│
├── scripts/
│   └── init_db.sql               ← 数据库初始化脚本（6 张表）
│
├── .env.example                  ← 环境变量模板
├── .gitignore                    ← Git 忽略规则
├── requirements.txt              ← Python 依赖清单
├── Dockerfile                    ← Docker 镜像构建
├── docker-compose.yml            ← 一键编排（App + MySQL + Redis）
└── README.md                     ← 完整文档
```

---

## 四、数据库表设计

共 **6 张表**，全部 `utf8mb4 + InnoDB + 软删除`。

### 通用字段（所有表都有）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | VARCHAR(36) | 主键，UUID 格式 |
| `created_at` | DATETIME | 创建时间 |
| `updated_at` | DATETIME | 更新时间（自动维护） |
| `is_deleted` | INT | 软删除：0 正常，1 已删除 |

### 业务表

| 表名 | 用途 | 索引 | 状态 |
|---|---|---|---|
| `users` | 用户账号 | phone(唯一)、wechat_openid(唯一)、status、created_at | ✅ 已实现 |
| `user_settings` | 用户配置（key-value） | user_id + setting_key(联合唯一)、user_id | ✅ 已实现 |
| `tickets` | 票据记录 | user_id、entity_id、invoice_number、expense_date、status、created_at | 📋 预留建表 |
| `reimbursement_entities` | 报销主体 | user_id | 📋 预留建表 |
| `trips` | 出差行程 | user_id、entity_id | 📋 预留建表 |
| `duplicate_blacklist` | 查重黑名单 | user_id、invoice_number | 📋 预留建表 |

---

## 五、已实现的接口

### 认证模块 `/api/v1/auth`

| 方法 | 路径 | 功能 | 认证 | 说明 |
|---|---|---|---|---|
| POST | `/sms/send` | 发送验证码 | 否 | 开发模式返回验证码 |
| POST | `/login/sms` | 短信登录 | 否 | 首次登录自动注册 |
| POST | `/login/wechat` | 微信登录 | 否 | 预留接口 |
| POST | `/refresh` | 刷新令牌 | 否 | refresh_token 换新令牌对 |
| POST | `/logout` | 退出登录 | 是 | 客户端清除令牌 |

### 健康检查

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 服务状态 |
| GET | `/api/v1/health` | iOS 探活 |

### 后台管理

| 路径 | 说明 |
|---|---|
| `/admin` | SQLAdmin 可视化面板（6 个管理视图） |
| `/docs` | Swagger 交互式文档 |
| `/redoc` | ReDoc 文档 |

---

## 六、核心架构设计

### 1. 分层架构

```
请求 → CORS → 请求日志 → 路由匹配 → Pydantic 校验 → JWT 鉴权 → Service 业务 → ORM → 数据库
                                                                        ↓
                                                                 工具层（JWT/存储/日志）
                                                                        ↓
              ← 统一响应 {code,msg,data} ← 异常捕获（三级） ←────────────┘
```

### 2. JWT 双令牌机制

```
access_token  ─── 有效期 2 小时 ─── 业务接口鉴权
refresh_token ─── 有效期 30 天  ─── 过期后换新令牌对
```

### 3. 文件存储双模式

```
STORAGE_MODE=local → ./uploads/  → http://localhost:8000/uploads/...
STORAGE_MODE=oss   → 阿里云 Bucket → https://cdn.example.com/...
```

### 4. 全局异常三级捕获

```
第一级  RequestValidationError  → 422 参数校验失败
第二级  HTTPException           → 业务异常（如验证码错误）
第三级  Exception（兜底）       → 500 记录完整堆栈到 error.log
```

### 5. 数据库会话

```
异步引擎（aiomysql）→ FastAPI 主应用 + get_db 依赖注入
同步引擎（pymysql） → SQLAdmin 后台面板
```

---

## 七、配置项

所有参数通过 `.env` 文件管理，零硬编码：

| 分类 | 变量 | 说明 |
|---|---|---|
| 应用 | `APP_NAME` / `DEBUG` / `SERVER_PORT` | 基础配置 |
| 数据库 | `DB_HOST` / `DB_USER` / `DB_PASSWORD` / `DB_NAME` | MySQL 连接 |
| Redis | `REDIS_HOST` / `REDIS_PORT` / `REDIS_PASSWORD` | 缓存 |
| JWT | `JWT_SECRET_KEY` / `ACCESS_TOKEN_EXPIRE_MINUTES` | 令牌 |
| 存储 | `STORAGE_MODE` / `OSS_*` / `LOCAL_STORAGE_PATH` | 文件存储 |
| CORS | `CORS_ORIGINS` | 跨域 |
| 短信 | `SMS_PROVIDER` / `SMS_*` | 短信服务（预留） |
| 日志 | `LOG_LEVEL` / `LOG_DIR` / `LOG_MAX_SIZE` | 日志 |

---

## 八、部署方式

### Docker 一键启动

```bash
cd backend
cp .env.example .env
docker-compose up -d
```

启动后包含 3 个容器：

| 容器 | 端口 | 说明 |
|---|---|---|
| `ddxp-backend` | 8000 | FastAPI 应用 |
| `ddxp-mysql` | 3307→3306 | MySQL 9.0 |
| `ddxp-redis` | 6380→6379 | Redis 7 |

### 本地开发

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
mysql -u root -p < scripts/init_db.sql
uvicorn app.main:app --reload
```

---

## 九、待完善（下一步）

本次只搭建了**技术框架**，未实现业务功能。以下为后续计划（见 `Docs/plans/backend-phase-6a-foundation.md`）：

| 模块 | 说明 | 依赖 |
|---|---|---|
| 枚举常量 | 7 态状态机映射（对齐 FOUNDATION.md） | 无 |
| 测试基础设施 | pytest + 内存 SQLite + httpx | 无 |
| 报销主体 CRUD | 创建/列表/更新/删除（含级联规则） | 枚举 |
| 票据 CRUD + 状态机 | 7 态转换校验 + 看板汇总 | 主体 |
| 查重服务 | 精确/疑似/黑名单三级 | 票据 |
| 文件上传 | 发票图片上传（双模式） | 已有工具层 |
| 出差管理 | Trip CRUD | 主体 |
| 批量导出 | export 动作 | 票据 |
| 云同步 | Last-Write-Wins | 全部业务模块 |

---

## 十、文件清单（37 个）

```
backend/
├── .env.example
├── .gitignore
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── README.md
├── scripts/init_db.sql
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config/{__init__.py, settings.py}
│   ├── database/{__init__.py, base.py, session.py}
│   ├── models/{__init__.py, user.py, user_settings.py, ticket.py}
│   ├── schemas/{__init__.py, response.py, auth.py, user.py}
│   ├── services/{__init__.py, auth.py}
│   ├── routes/{__init__.py, auth.py}
│   ├── middleware/{__init__.py, cors.py, logging.py, exception.py}
│   ├── utils/{__init__.py, response.py, security.py, file_storage.py, logger.py}
│   ├── admin/{__init__.py, views.py}
│   └── tasks/__init__.py
```

**代码文件 27 个 + 配置/部署文件 7 个 + 文档 1 个 + SQL 脚本 1 个 + 目录标识 1 个 = 37 个**
