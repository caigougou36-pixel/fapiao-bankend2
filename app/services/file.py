"""文件服务。upload（file_storage 存储 + sha256）+ delete（软删记录 + 物理删存储）。"""
import hashlib
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import UploadFile
from app.models.uploaded_file import UploadedFile
from app.utils.file_storage import file_storage


async def upload_file(db: AsyncSession, user_id: str, upload_file: UploadFile) -> UploadedFile:
    """上传：读内容算 sha256 → file_storage 存储 → INSERT uploaded_files。"""
    content = await upload_file.read()
    sha = hashlib.sha256(content).hexdigest()
    size = len(content)
    await upload_file.seek(0)  # 回头让 file_storage 再读一次
    url = await file_storage.save(upload_file)
    f = UploadedFile(
        user_id=user_id, file_name=upload_file.filename, file_size=size,
        content_type=upload_file.content_type, storage_type="local",
        storage_path=url, access_url=url, sha256=sha,
    )
    db.add(f)
    await db.commit()
    await db.refresh(f)
    return f


async def delete_file(db: AsyncSession, user_id: str, file_id: str) -> bool:
    """删除：软删 uploaded_files（is_deleted=1）+ 物理删存储。"""
    f = (await db.execute(select(UploadedFile).where(
        UploadedFile.id == file_id, UploadedFile.user_id == user_id, UploadedFile.is_deleted == 0
    ))).scalar_one_or_none()
    if not f:
        return False
    f.is_deleted = 1
    if f.access_url:
        await file_storage.delete(f.access_url)
    await db.commit()
    return True
