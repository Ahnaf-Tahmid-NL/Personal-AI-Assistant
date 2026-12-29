from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app.api.auth.controller import get_current_user
from app.api.chat.controller import get_chat_service
from app.api.chat.service import ChatService
from app.main import app


def make_user(user_id: int = 1, subscription: str = "free") -> SimpleNamespace:
    return SimpleNamespace(
        id=user_id,
        email="alice@example.com",
        username="alice",
        subscription=subscription,
        is_active=True,
    )


def make_mock_chat_service():
    db = AsyncMock()
    db.commit = AsyncMock()
    llm_service = AsyncMock()
    llm_service.generate_reply = AsyncMock(return_value="Hello! How can I help?")
    llm_service.generate_title = AsyncMock(return_value="FastAPI Help")
    llm_service.extract_important_memory = AsyncMock(return_value=None)

    service = ChatService(db=db, llm_service=llm_service)
    service.conversation_repo = AsyncMock()
    service.message_repo = AsyncMock()
    service.memory_repo = AsyncMock()
    service.subscription_repo = AsyncMock()
    service.user_role_repo = AsyncMock()
    service.user_role_repo.get_by_role = AsyncMock(return_value=None)

    service.conversation_repo.get_by_id_and_user = AsyncMock(
        return_value=SimpleNamespace(
            id=10, user_id=1, title="Existing chat", is_active=True
        )
    )
    service.memory_repo.get_relevant_memories = AsyncMock(return_value=[])
    service.message_repo.get_by_conversation = AsyncMock(return_value=[])
    service.message_repo.count_user_messages = AsyncMock(return_value=0)
    service.message_repo.create = AsyncMock(
        side_effect=[
            SimpleNamespace(id=101, role="user", content="Hi"),
            SimpleNamespace(id=102, role="assistant", content="Hello!"),
        ]
    )
    service.subscription_repo.get_tier_by_name = AsyncMock(return_value=None)
    return service, llm_service, db


def test_chat_success_with_memory_and_history():
    user = make_user(subscription="free")
    service, llm_service, db = make_mock_chat_service()

    service.memory_repo.get_relevant_memories = AsyncMock(
        return_value=[SimpleNamespace(memory="User prefers Python.")]
    )
    service.message_repo.get_by_conversation = AsyncMock(
        return_value=[
            SimpleNamespace(role="user", content="Previous question"),
            SimpleNamespace(role="assistant", content="Previous answer"),
        ]
    )
    llm_service.extract_important_memory = AsyncMock(
        return_value="User is building a FastAPI backend."
    )

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_chat_service] = lambda: service

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"conversation_id": 10, "message": "Help me with FastAPI"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["conversation_id"] == 10
        assert data["user_message_id"] == 101
        assert data["assistant_message_id"] == 102
        assert data["reply"] == "Hello! How can I help?"
        assert data["remaining_messages"] == 7

        llm_service.generate_reply.assert_awaited_once_with(
            history=[
                {"role": "user", "content": "Previous question"},
                {"role": "assistant", "content": "Previous answer"},
            ],
            user_message="Help me with FastAPI",
            memories=["User prefers Python."],
        )
        service.memory_repo.create.assert_awaited_once()
        db.commit.assert_awaited_once()
    finally:
        app.dependency_overrides.clear()


def test_chat_conversation_not_found_returns_404():
    user = make_user(subscription="free")
    service, _, _ = make_mock_chat_service()
    service.conversation_repo.get_by_id_and_user = AsyncMock(return_value=None)

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_chat_service] = lambda: service

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"conversation_id": 999, "message": "Hello"},
        )
        assert resp.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_chat_free_tier_limit_exceeded_returns_429():
    user = make_user(subscription="free")
    service, _, _ = make_mock_chat_service()
    service.subscription_repo.get_tier_by_name = AsyncMock(
        return_value=SimpleNamespace(
            name="free", message_limit=8, limit_period="per_conversation"
        )
    )
    service.message_repo.count_user_messages = AsyncMock(return_value=8)

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_chat_service] = lambda: service

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"conversation_id": 10, "message": "9th message"},
        )
        assert resp.status_code == 429
    finally:
        app.dependency_overrides.clear()


def test_chat_tier1_daily_limit_and_reset():
    user = make_user(subscription="tier-1")
    service, _, _ = make_mock_chat_service()
    service.subscription_repo.get_tier_by_name = AsyncMock(
        return_value=SimpleNamespace(
            name="tier-1", message_limit=20, limit_period="daily"
        )
    )
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    user_limit = SimpleNamespace(
        user_id=1, message_count=20, last_reset_at=yesterday
    )
    service.subscription_repo.get_or_create_user_limit = AsyncMock(
        return_value=user_limit
    )

    async def reset_side_effect(ul, now):
        ul.message_count = 0
        ul.last_reset_at = now
        return ul

    service.subscription_repo.reset_user_limit = AsyncMock(
        side_effect=reset_side_effect
    )

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_chat_service] = lambda: service

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"conversation_id": 10, "message": "New day message"},
        )
        assert resp.status_code == 200
        assert resp.json()["remaining_messages"] == 19
        service.subscription_repo.reset_user_limit.assert_awaited_once()
        service.subscription_repo.increment_user_limit.assert_awaited_once()
    finally:
        app.dependency_overrides.clear()


def test_chat_new_conversation_generates_llm_title():
    user = make_user(subscription="free")
    service, llm_service, db = make_mock_chat_service()
    created_conv = SimpleNamespace(
        id=20, user_id=1, title="New chat", is_active=True
    )
    service.conversation_repo.create = AsyncMock(return_value=created_conv)
    llm_service.generate_title = AsyncMock(return_value="Python Async Guide")

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_chat_service] = lambda: service

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"message": "Can you explain how async and await work in Python?"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["conversation_id"] == 20
        assert data["title"] == "Python Async Guide"
        assert created_conv.title == "Python Async Guide"
        llm_service.generate_title.assert_awaited_once_with(
            "Can you explain how async and await work in Python?"
        )
        db.commit.assert_awaited_once()
    finally:
        app.dependency_overrides.clear()


def test_chat_enforces_max_reply_characters_from_user_role():
    user = make_user(subscription="free")
    service, llm_service, _ = make_mock_chat_service()
    service.user_role_repo.get_by_role = AsyncMock(
        return_value=SimpleNamespace(
            role="free",
            conversation_message_limit=8,
            daily_message_limit=20,
            max_reply_characters=10,
        )
    )
    service.subscription_repo.get_or_create_user_limit = AsyncMock(
        return_value=SimpleNamespace(
            user_id=1, message_count=0, last_reset_at=datetime.now(timezone.utc)
        )
    )
    llm_service.generate_reply = AsyncMock(return_value="A" * 50)

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_chat_service] = lambda: service

    try:
        client = TestClient(app)
        resp = client.post(
            "/api/chat",
            json={"conversation_id": 10, "message": "Write a long reply"},
        )
        assert resp.status_code == 200
        assert resp.json()["reply"] == "A" * 10
        assert len(resp.json()["reply"]) == 10
    finally:
        app.dependency_overrides.clear()
