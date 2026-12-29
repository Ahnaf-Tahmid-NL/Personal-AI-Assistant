from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.user import User
from app.database.repositories.user_role_repository import UserRoleRepository
from app.schemas.user_role import (
    CreateUserRoleRequest,
    UpdateUserRoleLimitsRequest,
    UserRoleResponse,
)


class RoleNotFoundError(Exception):
    pass


class RoleAlreadyExistsError(Exception):
    pass


class RoleService:
    """Service handling admin management of user roles and message limits."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = UserRoleRepository(db)

    async def list_roles(self) -> list[UserRoleResponse]:
        roles = await self.repo.list_all()
        return [UserRoleResponse.model_validate(r) for r in roles]

    async def create_role(
        self, payload: CreateUserRoleRequest, admin: User
    ) -> UserRoleResponse:
        role_name = payload.role.strip()
        existing = await self.repo.get_by_role(role_name)
        if existing is not None:
            raise RoleAlreadyExistsError(f"Role '{role_name}' already exists.")

        user_role = await self.repo.create(
            role=role_name,
            daily_message_limit=payload.daily_message_limit,
            conversation_message_limit=payload.conversation_message_limit,
            max_reply_characters=payload.max_reply_characters,
            created_by=admin.id,
        )
        await self.db.commit()
        return UserRoleResponse.model_validate(user_role)

    async def update_role_limits(
        self,
        role_id: int,
        payload: UpdateUserRoleLimitsRequest,
        admin: User,
    ) -> UserRoleResponse:
        user_role = await self.repo.get_by_id(role_id)
        if user_role is None:
            raise RoleNotFoundError("Role not found.")

        updated = await self.repo.update(
            user_role,
            daily_message_limit=payload.daily_message_limit,
            conversation_message_limit=payload.conversation_message_limit,
            max_reply_characters=payload.max_reply_characters,
            updated_by=admin.id,
        )
        await self.db.commit()
        return UserRoleResponse.model_validate(updated)
