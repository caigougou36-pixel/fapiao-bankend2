"""
统一响应工具
所有接口返回固定格式：{"code": int, "msg": str, "data": Any}
code 语义：成功 = 0（对齐 iOS code==0 判成功）；错误 = HTTP 状态码（401/404/409/422/500，非 0）。
"""
from typing import Any
from fastapi.responses import JSONResponse


def success(data: Any = None, msg: str = "操作成功") -> dict:
    """成功响应。code=0；data 恒在（无数据为 None）。"""
    return {"code": 0, "msg": msg, "data": data}


def error(code: int = 500, msg: str = "操作失败", data: Any = None) -> dict:
    """错误响应。code 传 HTTP 状态码（非 0），iOS 据此判失败。"""
    return {"code": code, "msg": msg, "data": data}


def success_response(data: Any = None, msg: str = "操作成功") -> JSONResponse:
    """成功响应（JSONResponse 版）。code=0。"""
    return JSONResponse(content={"code": 0, "msg": msg, "data": data})


def error_response(
    code: int = 500, msg: str = "操作失败", data: Any = None, status_code: int = None
) -> JSONResponse:
    """错误响应（JSONResponse 版）。"""
    return JSONResponse(
        status_code=status_code or code,
        content={"code": code, "msg": msg, "data": data},
    )
