from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.user import User
from app.database.models.user_type import UserType


class UserRepository:
    """Repository for User and UserType database operations."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, user_id: int) -> User | None:
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create_default_user_type(
        self, type_name: str = "user"
    ) -> UserType:
        stmt = select(UserType).where(UserType.type == type_name)
        result = await self.db.execute(stmt)
        user_type = result.scalar_one_or_none()
        if user_type is not None:
            return user_type

        user_type = UserType(type=type_name, is_active=True)
        self.db.add(user_type)
        await self.db.flush()
        return user_type

    async def create_user(
        self,
        email: str,
        username: str,
        password_hash: str,
        type_id: int,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email,
            username=username,
            password_hash=password_hash,
            type_id=type_id,
            is_active=is_active,
        )
        self.db.add(user)
        await self.db.flush()
        await self.db.refresh(user)
        return user
