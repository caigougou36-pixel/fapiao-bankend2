"""文件上传 DTO（驼峰）。"""
from pydantic import BaseModel
from pydantic.alias_generators import to_camel


class _Camel(BaseModel):
    model_config = {"alias_generator": to_camel, "populate_by_name": True}


class FileUploadResponse(_Camel):
    file_id: str
    file_name: str | None = None
    file_size: int | None = None
    content_type: str | None = None
    access_url: str
    sha256: str | None = None

    @classmethod
    def from_model(cls, f) -> "FileUploadResponse":
        return cls(
            file_id=str(f.id), file_name=f.file_name, file_size=f.file_size,
            content_type=f.content_type, access_url=f.access_url, sha256=f.sha256,
        )
