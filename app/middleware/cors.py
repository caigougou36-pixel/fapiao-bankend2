"""
跨域中间件配置
支持本地开发调试和 iOS 移动端请求
- 本服务用 Bearer Header（非 cookie），默认 allow_credentials=False
- 若需要在 .env 中启用 credentials，必须同时指定明确域名列表（不能 "*"）
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config.settings import settings


def setup_cors(app: FastAPI):
    """配置跨域中间件"""
    origins = settings.CORS_ORIGINS
    allow_credentials = settings.CORS_ALLOW_CREDENTIALS

    # allow_credentials=True 时 origins 不能包含 "*"（浏览器会拒绝）
    if allow_credentials and "*" in origins:
        raise RuntimeError(
            "CORS 配置错误：allow_credentials=True 时不能使用通配符 '*'，"
            "请在 .env 中指定明确域名列表 CORS_ORIGINS"
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=allow_credentials,
        allow_methods=settings.CORS_ALLOW_METHODS,
        allow_headers=settings.CORS_ALLOW_HEADERS,
    )
