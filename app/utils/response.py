"""
统一响应工具
所有接口返回固定格式：{"code": int, "msg": str, "data": Any}
code 语义：成功 = 0（对齐 iOS code==0 判成功）；错误 = HTTP 状态码（401/404/409/422/500，非 0）。

阶段 0c：success / error / success_page 走 Pydantic（ResponseBase / PageResponse）校验，
不再裸 dict；data 键恒在（无数据为 null）。PageResponse 字段 camelCase。
"""
from typing import Any
from fastapi.responses import JSONResponse
from app.schemas.response import ResponseBase, PageResponse


def success(data: Any = None, msg: str = "操作成功") -> dict:
    """成功响应。code=0；data 恒在（无数据为 None）。"""
    return ResponseBase(code=0, msg=msg, data=data).model_dump(by_alias=True)


def error(code: int = 500, msg: str = "操作失败", data: Any = None) -> dict:
    """错误响应。code 传 HTTP 状态码（非 0），iOS 据此判失败；data 默认 null。"""
    return ResponseBase(code=code, msg=msg, data=data).model_dump(by_alias=True)


def success_page(items: list, total: int, page: int, page_size: int, total_pages: int) -> dict:
    """分页响应辅助。五键恒齐（camelCase）：items/total/page/pageSize/totalPages。"""
    return PageResponse(
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    ).model_dump(by_alias=True)


def success_response(data: Any = None, msg: str = "操作成功") -> JSONResponse:
    """成功响应（JSONResponse 版）。code=0。"""
    return JSONResponse(content=success(data, msg))


def error_response(
    code: int = 500, msg: str = "操作失败", data: Any = None, status_code: int = None
) -> JSONResponse:
    """错误响应（JSONResponse 版）。"""
    return JSONResponse(status_code=status_code or code, content=error(code, msg, data))
