from datetime import datetime, timedelta, timezone
import secrets
from urllib.parse import urlencode

import httpx
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.database.models.user import User
from app.database.repositories.user_repository import UserRepository
from app.database.repositories.user_session_repository import (
    UserSessionRepository,
)
from app.schemas.auth import (
    LoginRequest,
    OAuthProvider,
    SignupRequest,
    TokenResponse,
    UserResponse,
)


class AuthError(Exception):
    """Base authentication error."""


class ConflictError(AuthError):
    """Raised when a resource already exists."""


class UnauthorizedError(AuthError):
    """Raised when credentials or tokens are invalid."""


class BadRequestError(AuthError):
    """Raised when an auth request is malformed or unconfigured."""


class AuthService:
    """Business logic for user authentication and OAuth2."""

    def __init__(
        self,
        db: AsyncSession,
        user_repo: UserRepository | None = None,
        session_repo: UserSessionRepository | None = None,
    ) -> None:
        self.db = db
        self.user_repo = user_repo or UserRepository(db)
        self.session_repo = session_repo or UserSessionRepository(db)

    async def signup(self, payload: SignupRequest) -> TokenResponse:
        """Register a new user and issue JWT + refresh token."""
        if await self.user_repo.get_by_email(payload.email) is not None:
            raise ConflictError("Email is already registered.")
        if await self.user_repo.get_by_username(payload.username) is not None:
            raise ConflictError("Username is already taken.")

        user_type = await self.user_repo.get_or_create_default_user_type()
        user = await self.user_repo.create_user(
            email=payload.email,
            username=payload.username,
            password_hash=hash_password(payload.password),
            type_id=user_type.id,
        )
        token_response = await self._issue_tokens(user)
        await self.db.commit()
        return token_response

    async def login(self, payload: LoginRequest) -> TokenResponse:
        """Authenticate a user by email and password."""
        user = await self.user_repo.get_by_email(payload.email)
        if user is None or not verify_password(
            payload.password, user.password_hash
        ):
            raise UnauthorizedError("Invalid email or password.")
        if not user.is_active:
            raise UnauthorizedError("User account is inactive.")

        token_response = await self._issue_tokens(user)
        await self.db.commit()
        return token_response

    async def logout(self, refresh_token: str) -> None:
        """Revoke an active refresh token session."""
        session = await self.session_repo.get_active_by_token_hash(
            hash_token(refresh_token)
        )
        if session is not None:
            await self.session_repo.revoke_session(session)
            await self.db.commit()

    async def refresh_access_token(self, refresh_token: str) -> TokenResponse:
        """Validate a refresh token and issue a new access token."""
        session = await self.session_repo.get_active_by_token_hash(
            hash_token(refresh_token)
        )
        if session is None:
            raise UnauthorizedError("Invalid or expired refresh token.")

        user = await self.user_repo.get_by_id(session.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User account is inactive or missing.")

        await self.session_repo.revoke_session(session)
        token_response = await self._issue_tokens(user)
        await self.db.commit()
        return token_response

    async def get_user_from_token(self, token: str) -> User:
        """Decode an access JWT and return the corresponding active user."""
        try:
            payload = decode_access_token(token)
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid or expired access token.") from exc

        if payload.get("type") != "access" or "sub" not in payload:
            raise UnauthorizedError("Invalid token payload.")

        try:
            user_id = int(payload["sub"])
        except (TypeError, ValueError) as exc:
            raise UnauthorizedError("Invalid token subject.") from exc

        user = await self.user_repo.get_by_id(user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("User not found or inactive.")
        return user

    def get_oauth_authorization_url(self, provider: OAuthProvider) -> str:
        """Build the OAuth2 authorization URL for Google or GitHub."""
        if provider == OAuthProvider.GOOGLE:
            if (
                not settings.GOOGLE_CLIENT_ID
                or not settings.GOOGLE_REDIRECT_URI
            ):
                raise BadRequestError("Google OAuth2 is not configured.")
            params = urlencode(
                {
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "response_type": "code",
                    "scope": "openid email profile",
                    "access_type": "offline",
                    "prompt": "consent",
                }
            )
            return f"https://accounts.google.com/o/oauth2/v2/auth?{params}"

        if provider == OAuthProvider.GITHUB:
            if (
                not settings.GITHUB_CLIENT_ID
                or not settings.GITHUB_REDIRECT_URI
            ):
                raise BadRequestError("GitHub OAuth2 is not configured.")
            params = urlencode(
                {
                    "client_id": settings.GITHUB_CLIENT_ID,
                    "redirect_uri": settings.GITHUB_REDIRECT_URI,
                    "scope": "read:user user:email",
                }
            )
            return f"https://github.com/login/oauth/authorize?{params}"

        raise BadRequestError(f"Unsupported OAuth provider: {provider}")

    async def oauth_callback(
        self, provider: OAuthProvider, code: str
    ) -> TokenResponse:
        """Exchange OAuth2 code for user info, upsert user, and issue JWTs."""
        if not code:
            raise BadRequestError("Authorization code is required.")

        email, preferred_username = await self._fetch_oauth_user_info(
            provider, code
        )
        user = await self.user_repo.get_by_email(email)
        if user is None:
            username = await self._generate_unique_username(preferred_username)
            user_type = await self.user_repo.get_or_create_default_user_type()
            user = await self.user_repo.create_user(
                email=email,
                username=username,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                type_id=user_type.id,
            )
        elif not user.is_active:
            raise UnauthorizedError("User account is inactive.")

        token_response = await self._issue_tokens(user)
        await self.db.commit()
        return token_response

    async def _fetch_oauth_user_info(
        self, provider: OAuthProvider, code: str
    ) -> tuple[str, str]:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if provider == OAuthProvider.GOOGLE:
                return await self._fetch_google_user(client, code)
            if provider == OAuthProvider.GITHUB:
                return await self._fetch_github_user(client, code)
        raise BadRequestError(f"Unsupported OAuth provider: {provider}")

    async def _fetch_google_user(
        self, client: httpx.AsyncClient, code: str
    ) -> tuple[str, str]:
        if (
            not settings.GOOGLE_CLIENT_ID
            or not settings.GOOGLE_CLIENT_SECRET
            or not settings.GOOGLE_REDIRECT_URI
        ):
            raise BadRequestError("Google OAuth2 is not configured.")

        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            raise UnauthorizedError("Failed to exchange Google OAuth2 code.")
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise UnauthorizedError("Missing access token from Google.")

        user_resp = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if user_resp.status_code != 200:
            raise UnauthorizedError("Failed to fetch Google user profile.")

        data = user_resp.json()
        email = data.get("email")
        if not email:
            raise UnauthorizedError("Google account did not provide an email.")
        username = data.get("name") or email.split("@")[0]
        return email, username

    async def _fetch_github_user(
        self, client: httpx.AsyncClient, code: str
    ) -> tuple[str, str]:
        if (
            not settings.GITHUB_CLIENT_ID
            or not settings.GITHUB_CLIENT_SECRET
            or not settings.GITHUB_REDIRECT_URI
        ):
            raise BadRequestError("GitHub OAuth2 is not configured.")

        token_resp = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GITHUB_REDIRECT_URI,
            },
        )
        if token_resp.status_code != 200:
            raise UnauthorizedError("Failed to exchange GitHub OAuth2 code.")
        access_token = token_resp.json().get("access_token")
        if not access_token:
            raise UnauthorizedError("Missing access token from GitHub.")

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        }
        user_resp = await client.get(
            "https://api.github.com/user", headers=headers
        )
        if user_resp.status_code != 200:
            raise UnauthorizedError("Failed to fetch GitHub user profile.")
        user_data = user_resp.json()
        email = user_data.get("email")

        if not email:
            emails_resp = await client.get(
                "https://api.github.com/user/emails", headers=headers
            )
            if emails_resp.status_code == 200:
                emails = emails_resp.json()
                primary = next(
                    (
                        e["email"]
                        for e in emails
                        if e.get("primary") and e.get("verified")
                    ),
                    None,
                )
                email = primary or (
                    emails[0]["email"] if emails else None
                )

        if not email:
            raise UnauthorizedError("GitHub account did not provide an email.")
        username = user_data.get("login") or email.split("@")[0]
        return email, username

    async def _generate_unique_username(self, base: str) -> str:
        sanitized = "".join(
            ch if ch.isalnum() or ch in ("_", "-") else "_"
            for ch in base.strip()
        )[:80]
        if len(sanitized) < 3:
            sanitized = f"user_{secrets.token_hex(3)}"

        candidate = sanitized
        while await self.user_repo.get_by_username(candidate) is not None:
            candidate = f"{sanitized[:80]}_{secrets.token_hex(3)}"
        return candidate

    async def _issue_tokens(self, user: User) -> TokenResponse:
        access_token = create_access_token(
            subject=user.id,
            extra_claims={"email": user.email, "username": user.username},
        )
        refresh_token = generate_refresh_token()
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=settings.JWT_REFRESH_DAYS_TO_EXPIRE
        )
        await self.session_repo.create_session(
            user_id=user.id,
            refresh_token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.JWT_MINUTES_TO_EXPIRE * 60,
            user=UserResponse.model_validate(user),
        )
