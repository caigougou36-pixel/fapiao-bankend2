"""0c 响应规范单测：PageResponse camelCase + success/error/success_page。
success code=0 对齐 iOS（commit 467c457：iOS code==0 判成功）；data 键恒在。"""
from app.schemas.response import ResponseBase, PageResponse
from app.utils.response import success, error


def test_page_response_camelcase():
    d = PageResponse(items=[1, 2], total=2, page=1, page_size=20, total_pages=1).model_dump(by_alias=True)
    assert "pageSize" in d and "totalPages" in d            # camelCase
    assert "page_size" not in d and "total_pages" not in d  # snake 不外漏


def test_page_response_populate_by_name():
    # Python 内部仍可用 snake_case 构造
    d = PageResponse(items=[], total=0, page=1, page_size=10, total_pages=0)
    assert d.page_size == 10


def test_success_code_zero_and_data_always_present():
    d = success()
    assert d["code"] == 0                       # 对齐 iOS code==0 判成功
    assert "data" in d and d["data"] is None    # data 键恒在


def test_success_with_data():
    d = success({"k": "v"})
    assert d["code"] == 0 and d["data"] == {"k": "v"} and d["msg"] == "操作成功"


def test_error_http_code():
    d = error(404, "没找到")
    assert d["code"] == 404 and d["data"] is None


def test_success_page_keys_camelcase():
    from app.utils.response import success_page  # 函数内 import：缺失则本测试 error（功能缺失证据）
    d = success_page([], 0, 1, 20, 0)
    assert set(d.keys()) >= {"items", "total", "page", "pageSize", "totalPages"}
    assert "page_size" not in d and "total_pages" not in d
