from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.chat.service import (
    ChatService,
    ConversationNotFoundError,
    MessageLimitExceededError,
)
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationListResponse,
    ConversationResponse,
    CreateConversationRequest,
    MessageListResponse,
)
from app.services.llm_service import LLMService


def get_llm_service() -> LLMService:
    return LLMService()


def get_chat_service(
    db: AsyncSession = Depends(get_db),
    llm_service: LLMService = Depends(get_llm_service),
) -> ChatService:
    return ChatService(db, llm_service)


class ChatController:
    """Controller handling HTTP mapping for chat endpoints."""

    async def list_conversations(
        self,
        current_user: User,
        service: ChatService,
        limit: int = 20,
        offset: int = 0,
    ) -> ConversationListResponse:
        return await service.list_conversations(
            current_user, limit=limit, offset=offset
        )

    async def create_conversation(
        self,
        payload: CreateConversationRequest,
        current_user: User,
        service: ChatService,
    ) -> ConversationResponse:
        return await service.create_conversation(current_user, payload)

    async def list_messages(
        self,
        conversation_id: int,
        current_user: User,
        service: ChatService,
        limit: int = 20,
        before_id: int | None = None,
    ) -> MessageListResponse:
        try:
            return await service.list_messages(
                current_user,
                conversation_id=conversation_id,
                limit=limit,
                before_id=before_id,
            )
        except ConversationNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc

    async def send_message(
        self,
        payload: ChatRequest,
        current_user: User,
        service: ChatService,
    ) -> ChatResponse:
        try:
            return await service.send_message(current_user, payload)
        except ConversationNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
            ) from exc
        except MessageLimitExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)
            ) from exc
