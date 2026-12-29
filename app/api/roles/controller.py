from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth.controller import get_current_user
from app.api.roles.service import (
    RoleAlreadyExistsError,
    RoleNotFoundError,
    RoleService,
)
from app.database.models.user import User
from app.database.models.user_type import UserType
from app.database.session import get_db
from app.schemas.user_role import (
    CreateUserRoleRequest,
    UpdateUserRoleLimitsRequest,
    UserRoleResponse,
)


def get_role_service(db: AsyncSession = Depends(get_db)) -> RoleService:
    return RoleService(db)


async def require_admin(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    result = await db.execute(
        select(UserType).where(UserType.id == current_user.type_id)
    )
    user_type = result.scalar_one_or_none()
    if user_type is None or user_type.type.lower() != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return current_user


class RoleController:
    """Controller handling HTTP mapping for user role endpoints."""

    async def list_roles(self, service: RoleService) -> list[UserRoleResponse]:
        return await service.list_roles()

    async def create_role(
        self,
        payload: CreateUserRoleRequest,
        admin: User,
        service: RoleService,
    ) -> UserRoleResponse:
        try:
            return await service.create_role(payload, admin)
        except RoleAlreadyExistsError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=str(exc)
            ) from exc

    async def update_role_limits(
        self,
        role_id: int,
        payload: UpdateUserRoleLimitsRequest,
        admin: User,
        service: RoleService,
    ) -> UserRoleResponse:
        try:
            return await service.update_role_limits(role_id, payload, admin)
        except RoleNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
