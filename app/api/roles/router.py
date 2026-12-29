from fastapi import APIRouter, Depends, status

from app.api.roles.controller import (
    RoleController,
    get_role_service,
    require_admin,
)
from app.api.roles.service import RoleService
from app.database.models.user import User
from app.schemas.user_role import (
    CreateUserRoleRequest,
    UpdateUserRoleLimitsRequest,
    UserRoleResponse,
)

router = APIRouter(prefix="/roles", tags=["roles"])
controller = RoleController()


@router.get("", response_model=list[UserRoleResponse])
async def list_roles(
    _admin: User = Depends(require_admin),
    service: RoleService = Depends(get_role_service),
) -> list[UserRoleResponse]:
    return await controller.list_roles(service)


@router.post(
    "",
    response_model=UserRoleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_role(
    payload: CreateUserRoleRequest,
    admin: User = Depends(require_admin),
    service: RoleService = Depends(get_role_service),
) -> UserRoleResponse:
    return await controller.create_role(payload, admin, service)


@router.patch("/{role_id}", response_model=UserRoleResponse)
async def update_role_limits(
    role_id: int,
    payload: UpdateUserRoleLimitsRequest,
    admin: User = Depends(require_admin),
    service: RoleService = Depends(get_role_service),
) -> UserRoleResponse:
    return await controller.update_role_limits(role_id, payload, admin, service)
