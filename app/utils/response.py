"""
统一响应工具
所有接口返回固定格式：{"code": int, "msg": str, "data": Any}
"""
from typing import Any, Optional
from fastapi.responses import JSONResponse


def success(data: Any = None, msg: str = "操作成功") -> dict:
    """成功响应"""
    return {"code": 200, "msg": msg, "data": data}


def error(code: int = 500, msg: str = "操作失败", data: Any = None) -> dict:
    """错误响应"""
    return {"code": code, "msg": msg, "data": data}


def success_response(data: Any = None, msg: str = "操作成功") -> JSONResponse:
    """成功响应（直接返回 JSONResponse）"""
    return JSONResponse(content={"code": 200, "msg": msg, "data": data})


def error_response(
    code: int = 500, msg: str = "操作失败", data: Any = None, status_code: int = None
) -> JSONResponse:
    """错误响应（直接返回 JSONResponse）"""
    return JSONResponse(
        status_code=status_code or code,
        content={"code": code, "msg": msg, "data": data},
    )
