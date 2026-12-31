from fastapi import APIRouter, Depends, Response, status

from app.api.auth.controller import get_current_user
from app.api.memories.controller import MemoryController, get_memory_service
from app.api.memories.service import MemoryService
from app.database.models.user import User
from app.schemas.memory import (
    CreateMemoryRequest,
    MemoryListResponse,
    MemoryResponse,
)

router = APIRouter(prefix="/memories", tags=["memories"])
controller = MemoryController()


@router.get("", response_model=MemoryListResponse)
async def list_memories(
    current_user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> MemoryListResponse:
    return await controller.list_memories(current_user, service)


@router.post(
    "",
    response_model=MemoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_memory(
    payload: CreateMemoryRequest,
    current_user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> MemoryResponse:
    return await controller.create_memory(payload, current_user, service)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    service: MemoryService = Depends(get_memory_service),
) -> Response:
    await controller.delete_memory(memory_id, current_user, service)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
