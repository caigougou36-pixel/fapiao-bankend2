"""
请求日志中间件
记录每个请求的方法、路径、状态码、耗时
"""
import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("request_logger")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件"""

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()

        # 处理请求
        response = await call_next(request)

        # 计算耗时
        duration = (time.time() - start_time) * 1000

        # 记录请求日志
        logger.info(
            f"{request.method} {request.url.path} | "
            f"状态: {response.status_code} | "
            f"耗时: {duration:.1f}ms | "
            f"客户端: {request.client.host if request.client else 'unknown'}"
        )

        return response
