"""
FastAPI 应用入口
登登小票后端服务主文件
"""
import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config.settings import settings, validate_settings
from app.database.session import init_db, sync_engine
from app.middleware.cors import setup_cors
from app.middleware.exception import (
    validation_exception_handler,
    http_exception_handler,
    global_exception_handler,
)
from app.middleware.logging import RequestLoggingMiddleware
from app.routes import auth
from app.routes import entity
from app.routes import ticket
from app.routes import trip
from app.routes import file
from app.routes import sync
from app.routes.settings import router as settings_router  # 避开 app.config.settings 同名
from app.services.auth import AuthService
from app.utils.security import get_current_user
from app.utils.response import success
from app.database.session import get_db
from sqlalchemy.ext.asyncio import AsyncSession
from app.utils.logger import setup_logging
from app.admin.views import (
    UserAdmin,
    UserSettingsAdmin,
    TicketAdmin,
    ReimbursementEntityAdmin,
    TripAdmin,
    DuplicateBlacklistAdmin,
    UploadedFileAdmin,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # ===== 启动时执行 =====
    logger.info(f"启动中: {settings.APP_NAME} v{settings.APP_VERSION}")
    setup_logging()
    validate_settings()  # 校验关键配置，不合法则抛异常阻止启动
    await init_db()
    os.makedirs(settings.LOCAL_STORAGE_PATH, exist_ok=True)
    logger.info(f"启动完成: {settings.APP_NAME}")

    yield

    # ===== 关闭时执行 =====
    logger.info(f"正在关闭: {settings.APP_NAME}")


# ==================== 创建 FastAPI 应用实例 ====================
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "## 登登小票后端 API\n\n"
        "面向 iOS 客户端的票据管理后台服务。\n\n"
        "### 功能模块\n"
        "- 认证管理：短信登录、微信登录、令牌刷新\n"
        "- 票据管理：OCR 识别、查重、状态流转（预留）\n"
        "- 报销主体：多主体管理（预留）\n"
        "- 出差管理：行程与预算（预留）\n"
        "- 数据导出：批量导出（预留）\n\n"
        "### 通用说明\n"
        "- 所有接口返回格式：`{code, msg, data}`\n"
        "- 需要认证的接口请在 Header 添加：`Authorization: Bearer <token>`\n"
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ==================== 注册中间件 ====================
setup_cors(app)
app.add_middleware(RequestLoggingMiddleware)

# ==================== 注册异常处理器 ====================
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(Exception, global_exception_handler)

# ==================== 注册路由 ====================
app.include_router(auth.router)
app.include_router(entity.router)
app.include_router(ticket.router)
app.include_router(trip.router)
app.include_router(file.router)
app.include_router(sync.router)
app.include_router(settings_router)

# ==================== 静态文件服务 ====================
os.makedirs(settings.LOCAL_STORAGE_PATH, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.LOCAL_STORAGE_PATH), name="uploads")

# ==================== SQLAdmin 后台面板 ====================
try:
    from sqladmin import Admin
    admin = Admin(sync_engine, app, title="登登小票后台管理")
    admin.add_view(UserAdmin)
    admin.add_view(UserSettingsAdmin)
    admin.add_view(TicketAdmin)
    admin.add_view(ReimbursementEntityAdmin)
    admin.add_view(TripAdmin)
    admin.add_view(DuplicateBlacklistAdmin)
    admin.add_view(UploadedFileAdmin)
except Exception as e:
    logger.warning(f"SQLAdmin 初始化失败（不影响主服务）: {e}")


# ==================== /api/v1/me（iOS 调此路径，不带 auth 前缀）====================
@app.get("/api/v1/me", tags=["认证管理"], summary="获取当前登录用户信息")
async def get_me(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """iOS bootstrap 调此接口验证 token + 拿用户信息。"""
    try:
        info = await AuthService.get_user_info(db, current_user["user_id"])
        return success(data=info)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


# ==================== 健康检查接口 ====================
@app.get("/", tags=["健康检查"], summary="服务健康检查")
async def health_check():
    """服务健康检查接口"""
    return {
        "code": 200,
        "msg": "ok",
        "data": {
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "running",
        },
    }


@app.get("/api/v1/health", tags=["健康检查"], summary="API 健康检查")
async def api_health_check():
    """API 健康检查（供 iOS 客户端调用）"""
    return {"code": 200, "msg": "ok", "data": {"status": "healthy"}}
