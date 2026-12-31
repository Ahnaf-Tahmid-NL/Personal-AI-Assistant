from sqlalchemy.ext.asyncio import AsyncSession

from app.api.chat.service import DEFAULT_MAX_LONG_MEMORIES
from app.database.models.user import User
from app.database.repositories.memory_repository import (
    MemoryRepository,
    is_duplicate_memory,
)
from app.database.repositories.user_role_repository import UserRoleRepository
from app.schemas.memory import (
    CreateMemoryRequest,
    MemoryListResponse,
    MemoryResponse,
)


class MemoryNotFoundError(Exception):
    pass


class MemoryLimitExceededError(Exception):
    pass


class DuplicateMemoryError(Exception):
    pass


class MemoryService:
    """Service for managing user long-term memories (context)."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.memory_repo = MemoryRepository(db)
        self.user_role_repo = UserRoleRepository(db)

    async def get_limit_for_user(self, user: User) -> int:
        tier_name = user.subscription or "free"
        user_role = await self.user_role_repo.get_by_role(tier_name)
        if user_role is not None:
            return user_role.max_long_memories
        return DEFAULT_MAX_LONG_MEMORIES.get(tier_name, 8)

    async def list_memories(self, user: User) -> MemoryListResponse:
        items = await self.memory_repo.list_by_user(user.id)
        limit = await self.get_limit_for_user(user)
        count = len(items)
        return MemoryListResponse(
            items=[MemoryResponse.model_validate(m) for m in items],
            count=count,
            limit=limit,
            remaining=max(0, limit - count),
        )

    async def create_memory(
        self, user: User, payload: CreateMemoryRequest
    ) -> MemoryResponse:
        text = payload.memory.strip()
        if not text:
            raise ValueError("Memory cannot be empty.")

        limit = await self.get_limit_for_user(user)
        existing = await self.memory_repo.list_by_user(user.id)
        if len(existing) >= limit:
            raise MemoryLimitExceededError(
                f"Context memory limit of {limit} reached. "
                "Delete an existing memory to add a new one."
            )
        if is_duplicate_memory(text, [m.memory for m in existing]):
            raise DuplicateMemoryError(
                "A similar memory is already saved."
            )

        record = await self.memory_repo.create(
            user_id=user.id,
            memory=text,
            memory_type="manual",
            source="user",
            importance=5,
        )
        await self.db.commit()
        await self.db.refresh(record)
        return MemoryResponse.model_validate(record)

    async def delete_memory(self, user: User, memory_id: int) -> None:
        record = await self.memory_repo.get_by_id_and_user(memory_id, user.id)
        if record is None:
            raise MemoryNotFoundError("Memory not found.")
        await self.memory_repo.delete(record)
        await self.db.commit()
