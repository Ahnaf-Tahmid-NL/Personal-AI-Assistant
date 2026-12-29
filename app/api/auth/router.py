import json
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import RedirectResponse

from app.api.auth.controller import (
    AuthController,
    get_auth_service,
    get_current_user,
)
from app.api.auth.service import AuthService
from app.core.config import settings
from app.database.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    OAuthLoginResponse,
    OAuthProvider,
    RefreshTokenRequest,
    SignupRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])
controller = AuthController()


@router.post(
    "/signup",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def signup(
    payload: SignupRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    return await controller.signup(payload, service)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    return await controller.login(payload, service)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    payload: LogoutRequest,
    service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    return await controller.logout(payload, service)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshTokenRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    return await controller.refresh(payload, service)


@router.get("/me", response_model=UserResponse)
async def me(
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    return await controller.me(current_user)


@router.get("/oauth/{provider}/login", response_model=OAuthLoginResponse)
async def oauth_login(
    provider: OAuthProvider,
    service: AuthService = Depends(get_auth_service),
) -> OAuthLoginResponse:
    return await controller.oauth_login(provider, service)


@router.get("/oauth/{provider}/callback")
async def oauth_callback(
    provider: OAuthProvider,
    code: str = Query(..., min_length=1),
    service: AuthService = Depends(get_auth_service),
) -> RedirectResponse:
    token_response = await controller.oauth_callback(provider, code, service)
    fragment = urlencode(
        {
            "access_token": token_response.access_token,
            "refresh_token": token_response.refresh_token,
            "user": json.dumps(token_response.user.model_dump()),
        }
    )
    redirect_url = (
        f"{settings.FRONTEND_URL.rstrip('/')}"
        f"/auth/oauth/{provider.value}/callback#{fragment}"
    )
    return RedirectResponse(url=redirect_url, status_code=status.HTTP_302_FOUND)
