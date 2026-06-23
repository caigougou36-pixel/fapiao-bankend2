"""文件路由。JWT 鉴权 + user_id 隔离。"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.session import get_db
from app.utils.security import get_current_user
from app.utils.response import success
from app.utils.query import require_user_id
from app.services import file as file_service
from app.schemas.file import FileUploadResponse
from app.schemas.response import ResponseBase

router = APIRouter(prefix="/api/v1/files", tags=["文件管理"])


@router.post("/upload", response_model=ResponseBase, summary="上传文件（multipart）")
async def upload_file(file: UploadFile = File(...), current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    f = await file_service.upload_file(db, user_id, file)
    return success(data=FileUploadResponse.from_model(f).model_dump(by_alias=True), msg="上传成功")


@router.delete("/{file_id}", response_model=ResponseBase, summary="删除文件")
async def delete_file(file_id: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = require_user_id(current_user)
    ok = await file_service.delete_file(db, user_id, file_id)
    if not ok:
        raise HTTPException(status_code=404, detail="文件不存在")
    return success(msg="删除成功")
