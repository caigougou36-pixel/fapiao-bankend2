# 登登小票后端

登登小票 iOS 客户端配套后端服务，基于 FastAPI 构建。

## 技术栈

| 组件 | 技术 |
|---|---|
| 框架 | FastAPI (Python 3.12) |
| 数据库 | MySQL 9.0 (SQLAlchemy 异步 ORM) |
| 校验 | Pydantic V2 |
| 认证 | JWT (访问令牌 + 刷新令牌) |
| 文件存储 | 本地 / 阿里云 OSS 双模式 |
| 后台面板 | SQLAdmin |
| 部署 | Docker + Docker Compose |

## 快速开始

### 方式一：Docker 一键启动（推荐）

```bash
# 1. 进入后端目录
cd backend

# 2. 复制环境变量配置并填写必填项
cp .env.example .env
# 编辑 .env：
#   - JWT_SECRET_KEY（必须，非 DEBUG 模式下长度需 ≥32）
#   - DB_PASSWORD（必须）

# 3. 一键启动（FastAPI + MySQL）
docker-compose up -d

# 4. 查看服务状态
docker-compose ps
```

启动后访问：
- API 服务：http://localhost:8000
- Swagger 文档：http://localhost:8000/docs
- ReDoc 文档：http://localhost:8000/redoc
- 后台管理：http://localhost:8000/admin

### 方式二：本地开发

```bash
# 1. 创建虚拟环境（需 Python 3.10+，推荐 3.12）
python3.12 -m venv venv
source venv/bin/activate  # macOS/Linux

# 2. 安装依赖
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 3. 复制环境变量配置
cp .env.example .env
# 编辑 .env：填写 JWT_SECRET_KEY、DB_PASSWORD，按需调整 DB_HOST 等

# 4. 确保 MySQL 已启动，然后初始化数据库
mysql -u root -p < scripts/init_db.sql

# 5. 启动开发服务器
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## 项目结构

```
backend/
├── app/                        # 应用主目录
│   ├── main.py                 # FastAPI 入口
│   ├── config/                 # 配置层
│   │   └── settings.py         # 全局配置（环境变量）
│   ├── database/               # 数据库层
│   │   ├── base.py             # ORM 基类
│   │   └── session.py          # 会话管理（异步）
│   ├── models/                 # 数据模型层
│   │   ├── user.py             # 用户模型
│   │   ├── user_settings.py    # 用户配置模型
│   │   ├── sms_code.py         # 短信验证码模型
│   │   └── ticket.py           # 票据相关模型（预留）
│   ├── schemas/                # 数据校验层
│   │   ├── response.py         # 统一响应模型
│   │   ├── auth.py             # 认证校验模型
│   │   └── user.py             # 用户校验模型
│   ├── services/               # 业务逻辑层
│   │   └── auth.py             # 认证服务
│   ├── routes/                 # 路由层
│   │   └── auth.py             # 认证路由
│   ├── middleware/             # 中间件层
│   │   ├── cors.py             # 跨域配置
│   │   ├── logging.py          # 请求日志
│   │   └── exception.py        # 全局异常处理
│   ├── utils/                  # 工具层
│   │   ├── response.py         # 统一响应工具
│   │   ├── security.py         # JWT 安全工具
│   │   ├── file_storage.py     # 文件存储（OSS/本地）
│   │   └── logger.py           # 日志工具
│   ├── admin/                  # 后台管理
│   │   └── views.py            # SQLAdmin 视图
│   └── tasks/                  # 异步任务（预留）
├── scripts/
│   └── init_db.sql             # 数据库初始化脚本
├── docs/                       # 设计文档与变更记录
├── .env.example                # 环境变量模板
├── requirements.txt            # Python 依赖
├── Dockerfile                  # Docker 镜像
├── docker-compose.yml          # Docker 编排
└── README.md                   # 本文件
```

## API 概览

### 认证模块 `/api/v1/auth`

| 方法 | 路径 | 说明 | 认证 |
|---|---|---|---|
| POST | /api/v1/auth/sms/send | 发送短信验证码（60s 频率限制，5 分钟有效） | 否 |
| POST | /api/v1/auth/login/sms | 短信验证码登录 | 否 |
| POST | /api/v1/auth/login/wechat | 微信登录 | 否 |
| POST | /api/v1/auth/refresh | 刷新令牌 | 否 |
| POST | /api/v1/auth/logout | 退出登录 | 是 |

### 统一响应格式

```json
{
  "code": 200,
  "msg": "操作成功",
  "data": { ... }
}
```

### 认证方式

需要认证的接口在请求头添加：
```
Authorization: Bearer <access_token>
```

## 安全说明

- **验证码校验**：存入 DB，登录时真正比对（无固定验证码后门）
- **令牌状态复查**：每次请求查 DB 复查用户状态，禁用/删除账号的令牌立即失效
- **JWT 密钥**：启动时强制校验，非 DEBUG 模式下长度需 ≥32
- **CORS**：默认 `allow_credentials=False`（Bearer Header 模式），生产环境应在 `.env` 中覆盖为明确域名列表

## iOS 客户端对接说明

### 登录流程

```swift
// 1. 发送验证码
POST /api/v1/auth/sms/send  { "phone": "13800138000" }

// 2. 验证码登录（验证码从短信获取，开发环境看服务端日志）
POST /api/v1/auth/login/sms { "phone": "13800138000", "code": "xxxxxx" }

// 3. 保存返回的令牌
response.data.access_token  -> Keychain 存储
response.data.refresh_token -> Keychain 存储

// 4. 令牌过期后刷新
POST /api/v1/auth/refresh { "refresh_token": "xxx" }
```

## 环境变量

所有配置通过 `.env` 文件管理，详见 `.env.example`。

| 变量 | 说明 | 默认值 |
|---|---|---|
| DEBUG | 调试模式 | False |
| DB_HOST | MySQL 地址 | 127.0.0.1 |
| DB_PASSWORD | MySQL 密码 | （必须填写，启动校验） |
| JWT_SECRET_KEY | JWT 密钥 | （必须填写，启动校验） |
| STORAGE_MODE | 存储模式 | local |
| CORS_ORIGINS | CORS 域名列表 | ["*"] |
| CORS_ALLOW_CREDENTIALS | 是否允许凭证 | False |

## 生产部署

```bash
# 1. 修改 .env 中的生产配置（特别是 JWT_SECRET_KEY 和数据库密码）
# 2. 启动服务
docker-compose up -d

# 3. 配置 Nginx 反向代理（推荐）
# 4. 配置 HTTPS 证书
```

## 许可

内部项目，仅供开发使用。
