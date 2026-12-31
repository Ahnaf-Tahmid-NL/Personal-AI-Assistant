from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateMemoryRequest(BaseModel):
    memory: str = Field(..., min_length=1, max_length=1000)


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    memory: str
    memory_type: str | None = None
    source: str | None = None
    importance: int | None = None
    created_at: datetime


class MemoryListResponse(BaseModel):
    items: list[MemoryResponse]
    count: int
    limit: int
    remaining: int
