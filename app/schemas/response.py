"""
统一响应模型
定义所有接口通用的出参结构。

阶段 0c：
- ResponseBase: {code, msg, data}。code=0 表示成功（对齐 iOS code==0 判成功），
  非 0 为 HTTP 状态码（401/404/409/422/500…）。data 键恒在（无数据为 null）。
- PageResponse: 字段 camelCase 对齐 iOS Swift DTO（pageSize / totalPages）。
"""
from typing import Any
from pydantic import BaseModel, Field
from pydantic.alias_generators import to_camel


class ResponseBase(BaseModel):
    """统一响应基础模型。"""
    code: int = Field(default=0, description="状态码：0=成功（对齐 iOS）；非0=HTTP 状态码")
    msg: str = Field(default="操作成功", description="提示信息")
    data: Any = Field(default=None, description="响应数据（恒在，无数据为 null）")


class PageResponse(BaseModel):
    """分页响应数据模型。字段 camelCase 对齐 iOS Swift DTO。"""
    model_config = {"alias_generator": to_camel, "populate_by_name": True}

    items: list[Any] = Field(default_factory=list, description="数据列表")
    total: int = Field(default=0, description="总条数")
    page: int = Field(default=1, description="当前页码")
    page_size: int = Field(default=20, description="每页条数")
    total_pages: int = Field(default=0, description="总页数")


class TokenData(BaseModel):
    """令牌响应数据"""
    access_token: str = Field(..., description="访问令牌")
    refresh_token: str = Field(..., description="刷新令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    expires_in: int = Field(..., description="过期时间（秒）")
