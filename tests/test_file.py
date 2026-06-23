"""file 模块测试：upload（sha256 + 存储）+ delete（软删 + 物理删）+ 鉴权依赖。"""


async def test_route_upload(client):
    r = await client.post("/api/v1/files/upload", files={"file": ("test.jpg", b"fake-image-bytes", "image/jpeg")})
    assert r.status_code == 200
    d = r.json()["data"]
    assert "fileId" in d and "accessUrl" in d and len(d["sha256"]) == 64
    assert d["fileName"] == "test.jpg" and d["fileSize"] == len(b"fake-image-bytes")


async def test_route_delete(client):
    r = await client.post("/api/v1/files/upload", files={"file": ("t.jpg", b"x", "image/jpeg")})
    fid = r.json()["data"]["fileId"]
    r2 = await client.delete(f"/api/v1/files/{fid}")
    assert r2.status_code == 200
    r3 = await client.delete(f"/api/v1/files/{fid}")  # 再删 404
    assert r3.status_code == 404


def test_upload_route_requires_auth():
    """upload 路由声明了 get_current_user 依赖（强制鉴权）。"""
    from app.main import app
    from app.utils.security import get_current_user
    route = next((r for r in app.routes if getattr(r, "path", "") == "/api/v1/files/upload"), None)
    assert route is not None
    dep_names = [d.call.__name__ for d in route.dependant.dependencies]
    assert "get_current_user" in dep_names
