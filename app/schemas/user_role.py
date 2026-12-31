from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateUserRoleRequest(BaseModel):
    role: str = Field(..., min_length=1, max_length=50)
    daily_message_limit: int = Field(..., ge=0)
    conversation_message_limit: int = Field(..., ge=0)
    max_reply_characters: int = Field(..., ge=0)
    max_long_memories: int = Field(..., ge=0)
    max_file_uploads_per_chat: int = Field(..., ge=0)


class UpdateUserRoleLimitsRequest(BaseModel):
    daily_message_limit: int | None = Field(default=None, ge=0)
    conversation_message_limit: int | None = Field(default=None, ge=0)
    max_reply_characters: int | None = Field(default=None, ge=0)
    max_long_memories: int | None = Field(default=None, ge=0)
    max_file_uploads_per_chat: int | None = Field(default=None, ge=0)


class UserRoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    daily_message_limit: int
    conversation_message_limit: int
    max_reply_characters: int
    max_long_memories: int
    max_file_uploads_per_chat: int
    created_by: int | None
    created_at: datetime
    updated_by: int | None
    updated_at: datetime | None
