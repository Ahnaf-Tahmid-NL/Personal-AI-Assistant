from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentUploadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    conversation_id: int | None
    conversation_title: str | None = None
    file_name: str
    file_type: str
    file_path: str
    file_size: int
    storage_provider: str
    chunk_count: int
    created_at: datetime


class DocumentItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    conversation_id: int | None
    file_name: str
    file_type: str
    file_size: int
    storage_provider: str
    created_at: datetime
