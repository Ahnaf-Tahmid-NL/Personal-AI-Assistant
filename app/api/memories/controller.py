from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.memories.service import (
    DuplicateMemoryError,
    MemoryLimitExceededError,
    MemoryNotFoundError,
    MemoryService,
)
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.memory import (
    CreateMemoryRequest,
    MemoryListResponse,
    MemoryResponse,
)


def get_memory_service(
    db: AsyncSession = Depends(get_db),
) -> MemoryService:
    return MemoryService(db)


class MemoryController:
    async def list_memories(
        self, user: User, service: MemoryService
    ) -> MemoryListResponse:
        return await service.list_memories(user)

    async def create_memory(
        self,
        payload: CreateMemoryRequest,
        user: User,
        service: MemoryService,
    ) -> MemoryResponse:
        try:
            return await service.create_memory(user, payload)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except DuplicateMemoryError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            ) from exc
        except MemoryLimitExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=str(exc),
            ) from exc

    async def delete_memory(
        self,
        memory_id: int,
        user: User,
        service: MemoryService,
    ) -> None:
        try:
            await service.delete_memory(user, memory_id)
        except MemoryNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc
