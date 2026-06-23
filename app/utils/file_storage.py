"""
文件存储工具
支持双模式：本地存储（开发环境）和阿里云 OSS（生产环境）
通过 STORAGE_MODE 环境变量切换
"""
import os
import uuid
import logging
from pathlib import Path
from fastapi import UploadFile
from app.config.settings import settings

logger = logging.getLogger(__name__)


class FileStorage:
    """文件存储抽象类，支持本地和 OSS 双模式"""

    async def save(self, file: UploadFile, directory: str = "receipts") -> str:
        """
        保存上传文件
        Args:
            file: FastAPI 上传文件对象
            directory: 存储子目录
        Returns:
            文件访问 URL
        """
        if settings.STORAGE_MODE == "oss":
            return await self._save_oss(file, directory)
        return await self._save_local(file, directory)

    async def _check_size(self, file: UploadFile) -> None:
        """读全部内容取大小，再 seek(0) 回头（Starlette UploadFile.seek 不支持 whence 参数）。"""
        content = await file.read()
        if len(content) > settings.OSS_UPLOAD_MAX_SIZE:
            raise ValueError(
                f"文件超过 {settings.OSS_UPLOAD_MAX_SIZE // 1048576}MB 限制"
            )
        await file.seek(0)

    async def _save_local(self, file: UploadFile, directory: str) -> str:
        """本地文件存储"""
        await self._check_size(file)

        save_dir = os.path.join(settings.LOCAL_STORAGE_PATH, directory)
        os.makedirs(save_dir, exist_ok=True)

        # 生成唯一文件名
        ext = os.path.splitext(file.filename or ".jpg")[1]
        filename = f"{uuid.uuid4().hex}{ext}"
        filepath = os.path.join(save_dir, filename)

        # 写入文件
        content = await file.read()
        with open(filepath, "wb") as f:
            f.write(content)

        logger.info(f"文件已保存到本地: {filepath}")
        return f"/uploads/{directory}/{filename}"

    async def _save_oss(self, file: UploadFile, directory: str) -> str:
        """阿里云 OSS 文件存储"""
        await self._check_size(file)

        try:
            import oss2
        except ImportError:
            logger.error("oss2 未安装，请执行 pip install oss2")
            raise RuntimeError("OSS 依赖未安装")

        auth = oss2.Auth(settings.OSS_ACCESS_KEY_ID, settings.OSS_ACCESS_KEY_SECRET)
        bucket = oss2.Bucket(auth, settings.OSS_ENDPOINT, settings.OSS_BUCKET_NAME)

        # 生成 OSS 对象键
        ext = os.path.splitext(file.filename or ".jpg")[1]
        key = f"{directory}/{uuid.uuid4().hex}{ext}"

        # 上传到 OSS
        content = await file.read()
        bucket.put_object(key, content)

        # 构建访问 URL
        if settings.OSS_CUSTOM_DOMAIN:
            url = f"https://{settings.OSS_CUSTOM_DOMAIN}/{key}"
        else:
            url = f"https://{settings.OSS_BUCKET_NAME}.{settings.OSS_ENDPOINT}/{key}"

        logger.info(f"文件已上传到 OSS: {key}")
        return url

    async def delete(self, file_url: str) -> bool:
        """删除文件"""
        if settings.STORAGE_MODE == "local":
            return self._delete_local(file_url)
        return await self._delete_oss(file_url)

    def _delete_local(self, file_url: str) -> bool:
        """
        删除本地文件
        用 LOCAL_STORAGE_PATH 作为基目录，不假设 CWD
        """
        try:
            base = Path(settings.LOCAL_STORAGE_PATH).resolve()
            if file_url.startswith("/uploads/"):
                relative = file_url[len("/uploads/"):]
                filepath = base / relative
            else:
                filepath = Path(file_url)
            if filepath.exists():
                filepath.unlink()
                logger.info(f"本地文件已删除: {filepath}")
                return True
        except Exception as e:
            logger.error(f"删除本地文件失败: {e}")
        return False

    @staticmethod
    def _extract_oss_key(file_url: str) -> str:
        """
        从 OSS URL 提取 object key，不依赖固定域名后缀
        - 标准域名：https://bucket.oss-cn-hangzhou.aliyuncs.com/key...
        - 自定义域名：https://cdn.example.com/key...
        """
        idx = file_url.find("/", 8)  # 跳过 https://
        return file_url[idx + 1:] if idx > 0 else file_url

    async def _delete_oss(self, file_url: str) -> bool:
        """删除 OSS 文件"""
        try:
            import oss2
            auth = oss2.Auth(settings.OSS_ACCESS_KEY_ID, settings.OSS_ACCESS_KEY_SECRET)
            bucket = oss2.Bucket(auth, settings.OSS_ENDPOINT, settings.OSS_BUCKET_NAME)
            key = self._extract_oss_key(file_url)
            bucket.delete_object(key)
            logger.info(f"OSS 文件已删除: {key}")
            return True
        except Exception as e:
            logger.error(f"删除 OSS 文件失败: {e}")
            return False


# 全局文件存储实例
file_storage = FileStorage()
