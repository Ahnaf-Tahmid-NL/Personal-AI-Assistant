from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth.service import (
    AuthService,
    BadRequestError,
    ConflictError,
    UnauthorizedError,
)
from app.database.models.user import User
from app.database.session import get_db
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

bearer_scheme = HTTPBearer(auto_error=False)


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    service: AuthService = Depends(get_auth_service),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return await service.get_user_from_token(credentials.credentials)
    except UnauthorizedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


class AuthController:
    """Controller handling HTTP mapping for authentication endpoints."""

    async def signup(
        self, payload: SignupRequest, service: AuthService
    ) -> TokenResponse:
        try:
            return await service.signup(payload)
        except ConflictError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=str(exc)
            ) from exc

    async def login(
        self, payload: LoginRequest, service: AuthService
    ) -> TokenResponse:
        try:
            return await service.login(payload)
        except UnauthorizedError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
            ) from exc

    async def logout(
        self, payload: LogoutRequest, service: AuthService
    ) -> MessageResponse:
        await service.logout(payload.refresh_token)
        return MessageResponse(message="Logged out successfully.")

    async def refresh(
        self, payload: RefreshTokenRequest, service: AuthService
    ) -> TokenResponse:
        try:
            return await service.refresh_access_token(payload.refresh_token)
        except UnauthorizedError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
            ) from exc

    async def me(self, current_user: User) -> UserResponse:
        return UserResponse.model_validate(current_user)

    async def oauth_login(
        self, provider: OAuthProvider, service: AuthService
    ) -> OAuthLoginResponse:
        try:
            url = service.get_oauth_authorization_url(provider)
            return OAuthLoginResponse(authorization_url=url, provider=provider)
        except BadRequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc

    async def oauth_callback(
        self, provider: OAuthProvider, code: str, service: AuthService
    ) -> TokenResponse:
        try:
            return await service.oauth_callback(provider, code)
        except BadRequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
            ) from exc
        except UnauthorizedError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)
            ) from exc
