from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.user_role import UserRole


class UserRoleRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_all(self) -> list[UserRole]:
        result = await self.db.execute(
            select(UserRole).order_by(UserRole.id.asc())
        )
        return list(result.scalars().all())

    async def get_by_id(self, role_id: int) -> UserRole | None:
        result = await self.db.execute(
            select(UserRole).where(UserRole.id == role_id)
        )
        return result.scalar_one_or_none()

    async def get_by_role(self, role_name: str) -> UserRole | None:
        result = await self.db.execute(
            select(UserRole).where(UserRole.role == role_name)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        role: str,
        daily_message_limit: int,
        conversation_message_limit: int,
        max_reply_characters: int,
        created_by: int | None = None,
    ) -> UserRole:
        user_role = UserRole(
            role=role,
            daily_message_limit=daily_message_limit,
            conversation_message_limit=conversation_message_limit,
            max_reply_characters=max_reply_characters,
            created_by=created_by,
        )
        self.db.add(user_role)
        await self.db.flush()
        await self.db.refresh(user_role)
        return user_role

    async def update(
        self,
        user_role: UserRole,
        daily_message_limit: int | None = None,
        conversation_message_limit: int | None = None,
        max_reply_characters: int | None = None,
        updated_by: int | None = None,
    ) -> UserRole:
        if daily_message_limit is not None:
            user_role.daily_message_limit = daily_message_limit
        if conversation_message_limit is not None:
            user_role.conversation_message_limit = conversation_message_limit
        if max_reply_characters is not None:
            user_role.max_reply_characters = max_reply_characters
        user_role.updated_by = updated_by
        await self.db.flush()
        await self.db.refresh(user_role)
        return user_role
