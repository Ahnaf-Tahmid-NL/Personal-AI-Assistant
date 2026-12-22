from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import pytest

from app.api.auth.controller import get_auth_service
from app.api.auth.service import AuthService
from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
)
from app.main import app


def make_user(
    user_id: int = 1,
    email: str = "alice@example.com",
    username: str = "alice",
    password: str = "StrongPass123!",
    is_active: bool = True,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=user_id,
        email=email,
        username=username,
        password_hash=hash_password(password),
        type_id=1,
        is_active=is_active,
    )


def make_mock_service():
    db = AsyncMock()
    db.commit = AsyncMock()
    user_repo = AsyncMock()
    session_repo = AsyncMock()
    session_repo.create_session = AsyncMock()
    session_repo.revoke_session = AsyncMock()
    service = AuthService(db=db, user_repo=user_repo, session_repo=session_repo)
    return service, db, user_repo, session_repo


@pytest.fixture
def client_and_mocks():
    service, db, user_repo, session_repo = make_mock_service()
    app.dependency_overrides[get_auth_service] = lambda: service
    with TestClient(app) as client:
        yield client, service, db, user_repo, session_repo
    app.dependency_overrides.clear()


def test_signup_success(client_and_mocks):
    client, _, db, user_repo, session_repo = client_and_mocks
    user_repo.get_by_email.return_value = None
    user_repo.get_by_username.return_value = None
    user_repo.get_or_create_default_user_type.return_value = SimpleNamespace(
        id=1, type="user"
    )
    user_repo.create_user.return_value = make_user()

    resp = client.post(
        f"{settings.API_PREFIX}/auth/signup",
        json={
            "email": "alice@example.com",
            "username": "alice",
            "password": "StrongPass123!",
        },
    )

    assert resp.status_code == 201
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "alice@example.com"
    decoded = decode_access_token(data["access_token"])
    assert decoded["sub"] == "1"
    session_repo.create_session.assert_awaited_once()
    db.commit.assert_awaited_once()


def test_signup_duplicate_email_returns_409(client_and_mocks):
    client, _, _, user_repo, _ = client_and_mocks
    user_repo.get_by_email.return_value = make_user()

    resp = client.post(
        f"{settings.API_PREFIX}/auth/signup",
        json={
            "email": "alice@example.com",
            "username": "alice",
            "password": "StrongPass123!",
        },
    )

    assert resp.status_code == 409


def test_login_success(client_and_mocks):
    client, _, db, user_repo, session_repo = client_and_mocks
    user_repo.get_by_email.return_value = make_user()

    resp = client.post(
        f"{settings.API_PREFIX}/auth/login",
        json={
            "email": "alice@example.com",
            "password": "StrongPass123!",
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    session_repo.create_session.assert_awaited_once()
    db.commit.assert_awaited_once()


def test_login_invalid_password_returns_401(client_and_mocks):
    client, _, _, user_repo, _ = client_and_mocks
    user_repo.get_by_email.return_value = make_user()

    resp = client.post(
        f"{settings.API_PREFIX}/auth/login",
        json={
            "email": "alice@example.com",
            "password": "WrongPassword!",
        },
    )

    assert resp.status_code == 401


def test_logout_revokes_session(client_and_mocks):
    client, _, db, _, session_repo = client_and_mocks
    active_session = SimpleNamespace(
        id=10,
        user_id=1,
        refresh_token_hash=hash_token("my-refresh-token"),
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        revoked_at=None,
    )
    session_repo.get_active_by_token_hash.return_value = active_session

    resp = client.post(
        f"{settings.API_PREFIX}/auth/logout",
        json={"refresh_token": "my-refresh-token"},
    )

    assert resp.status_code == 200
    assert resp.json()["message"] == "Logged out successfully."
    session_repo.revoke_session.assert_awaited_once_with(active_session)
    db.commit.assert_awaited_once()


def test_refresh_rotates_token(client_and_mocks):
    client, _, db, user_repo, session_repo = client_and_mocks
    active_session = SimpleNamespace(
        id=10,
        user_id=1,
        refresh_token_hash=hash_token("old-refresh-token"),
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        revoked_at=None,
    )
    session_repo.get_active_by_token_hash.return_value = active_session
    user_repo.get_by_id.return_value = make_user()

    resp = client.post(
        f"{settings.API_PREFIX}/auth/refresh",
        json={"refresh_token": "old-refresh-token"},
    )

    assert resp.status_code == 200
    assert "access_token" in resp.json()
    session_repo.revoke_session.assert_awaited_once_with(active_session)
    session_repo.create_session.assert_awaited_once()
    db.commit.assert_awaited_once()


def test_me_requires_valid_bearer_token(client_and_mocks):
    client, _, _, user_repo, _ = client_and_mocks
    user_repo.get_by_id.return_value = make_user()
    token = create_access_token(subject=1)

    unauth_resp = client.get(f"{settings.API_PREFIX}/auth/me")
    assert unauth_resp.status_code == 401

    auth_resp = client.get(
        f"{settings.API_PREFIX}/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert auth_resp.status_code == 200
    assert auth_resp.json()["email"] == "alice@example.com"


def test_oauth_login_urls(client_and_mocks, monkeypatch):
    client, _, _, _, _ = client_and_mocks
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "google-cid")
    monkeypatch.setattr(
        settings, "GOOGLE_REDIRECT_URI", "http://localhost:8000/cb"
    )
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "github-cid")
    monkeypatch.setattr(
        settings, "GITHUB_REDIRECT_URI", "http://localhost:8000/cb"
    )

    g_resp = client.get(f"{settings.API_PREFIX}/auth/oauth/google/login")
    assert g_resp.status_code == 200
    assert "accounts.google.com" in g_resp.json()["authorization_url"]

    gh_resp = client.get(f"{settings.API_PREFIX}/auth/oauth/github/login")
    assert gh_resp.status_code == 200
    assert "github.com/login/oauth/authorize" in gh_resp.json()["authorization_url"]


def test_oauth_google_callback_creates_user_and_issues_jwt(
    client_and_mocks, monkeypatch
):
    client, _, db, user_repo, session_repo = client_and_mocks
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "google-cid")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "google-secret")
    monkeypatch.setattr(
        settings, "GOOGLE_REDIRECT_URI", "http://localhost:8000/cb"
    )

    user_repo.get_by_email.return_value = None
    user_repo.get_by_username.return_value = None
    user_repo.get_or_create_default_user_type.return_value = SimpleNamespace(
        id=1, type="user"
    )
    user_repo.create_user.return_value = make_user(
        email="oauth@gmail.com", username="OAuth_User"
    )

    token_response = MagicMock(status_code=200)
    token_response.json.return_value = {"access_token": "google-access"}
    userinfo_response = MagicMock(status_code=200)
    userinfo_response.json.return_value = {
        "email": "oauth@gmail.com",
        "name": "OAuth User",
    }

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=token_response)
    mock_client.get = AsyncMock(return_value=userinfo_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("app.api.auth.service.httpx.AsyncClient", return_value=mock_client):
        resp = client.get(
            f"{settings.API_PREFIX}/auth/oauth/google/callback?code=auth-code"
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["email"] == "oauth@gmail.com"
    session_repo.create_session.assert_awaited_once()
    db.commit.assert_awaited_once()


def test_oauth_github_callback_fetches_primary_email(
    client_and_mocks, monkeypatch
):
    client, _, db, user_repo, session_repo = client_and_mocks
    monkeypatch.setattr(settings, "GITHUB_CLIENT_ID", "gh-cid")
    monkeypatch.setattr(settings, "GITHUB_CLIENT_SECRET", "gh-secret")
    monkeypatch.setattr(
        settings, "GITHUB_REDIRECT_URI", "http://localhost:8000/cb"
    )

    user_repo.get_by_email.return_value = make_user(
        email="gh@example.com", username="ghuser"
    )

    token_response = MagicMock(status_code=200)
    token_response.json.return_value = {"access_token": "gh-access"}
    user_response = MagicMock(status_code=200)
    user_response.json.return_value = {"login": "ghuser", "email": None}
    emails_response = MagicMock(status_code=200)
    emails_response.json.return_value = [
        {"email": "gh@example.com", "primary": True, "verified": True}
    ]

    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=token_response)
    mock_client.get = AsyncMock(side_effect=[user_response, emails_response])
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("app.api.auth.service.httpx.AsyncClient", return_value=mock_client):
        resp = client.get(
            f"{settings.API_PREFIX}/auth/oauth/github/callback?code=gh-code"
        )

    assert resp.status_code == 200
    assert resp.json()["user"]["email"] == "gh@example.com"
    session_repo.create_session.assert_awaited_once()
    db.commit.assert_awaited_once()
