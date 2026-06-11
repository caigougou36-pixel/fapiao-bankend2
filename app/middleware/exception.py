"""
全局异常处理中间件
统一捕获所有异常，返回标准格式响应
"""
import logging
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """参数校验异常处理"""
    errors = exc.errors()
    detail_list = []
    for error in errors:
        loc = ".".join(str(l) for l in error.get("loc", [])[1:])
        msg = error.get("msg", "未知错误")
        detail_list.append(f"{loc}: {msg}")
    detail = "; ".join(detail_list)

    logger.warning(f"参数校验失败 [{request.method} {request.url.path}]: {detail}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"code": 422, "msg": f"参数校验失败: {detail}", "data": None},
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """HTTP 异常处理"""
    logger.warning(
        f"HTTP 异常 [{request.method} {request.url.path}]: "
        f"{exc.status_code} - {exc.detail}"
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.status_code, "msg": str(exc.detail), "data": None},
    )


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """全局未捕获异常处理"""
    logger.error(
        f"未捕获异常 [{request.method} {request.url.path}]: {exc}",
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"code": 500, "msg": "服务器内部错误", "data": None},
    )
