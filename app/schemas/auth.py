from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OAuthProvider(str, Enum):
    GOOGLE = "google"
    GITHUB = "github"


class SignupRequest(BaseModel):
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    username: str
    type_id: int
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class OAuthLoginResponse(BaseModel):
    authorization_url: str
    provider: OAuthProvider


class MessageResponse(BaseModel):
    message: str
