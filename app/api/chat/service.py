from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.user import User
from app.database.repositories.conversation_repository import (
    ConversationRepository,
)
from app.database.repositories.document_repository import DocumentRepository
from app.database.repositories.memory_repository import (
    MemoryRepository,
    is_duplicate_memory,
)
from app.database.repositories.message_repository import MessageRepository
from app.database.repositories.subscription_repository import (
    SubscriptionRepository,
)
from app.database.repositories.user_role_repository import UserRoleRepository
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationListResponse,
    ConversationResponse,
    CreateConversationRequest,
    MessageListResponse,
    MessageResponse,
)
from app.services.llm_service import LLMService

DEFAULT_TIER_LIMITS = {
    "free": (8, "per_conversation"),
    "tier-1": (20, "daily"),
    "tier-2": (50, "daily"),
}

DEFAULT_MAX_REPLY_CHARACTERS = {
    "free": 1500,
    "tier-1": 5000,
    "tier-2": 15000,
    "admin": 15000,
}

DEFAULT_MAX_LONG_MEMORIES = {
    "free": 8,
    "tier-1": 16,
    "tier-2": 32,
    "admin": 32,
}


class ConversationNotFoundError(Exception):
    pass


class MessageLimitExceededError(Exception):
    pass


class ChatService:
    """Service handling conversational AI, memory retrieval, and tier limits."""

    def __init__(self, db: AsyncSession, llm_service: LLMService) -> None:
        self.db = db
        self.llm_service = llm_service
        self.conversation_repo = ConversationRepository(db)
        self.document_repo = DocumentRepository(db)
        self.message_repo = MessageRepository(db)
        self.memory_repo = MemoryRepository(db)
        self.subscription_repo = SubscriptionRepository(db)
        self.user_role_repo = UserRoleRepository(db)

    async def list_conversations(
        self, user: User, limit: int = 20, offset: int = 0
    ) -> ConversationListResponse:
        items, total = await self.conversation_repo.list_by_user(
            user.id, limit=limit, offset=offset
        )
        return ConversationListResponse(
            items=[ConversationResponse.model_validate(c) for c in items],
            total=total,
            has_more=(offset + len(items)) < total,
        )

    async def create_conversation(
        self, user: User, payload: CreateConversationRequest
    ) -> ConversationResponse:
        title = payload.title.strip() if payload.title else "New chat"
        conversation = await self.conversation_repo.create(
            user.id, title=title or "New chat"
        )
        await self.db.commit()
        await self.db.refresh(conversation)
        return ConversationResponse.model_validate(conversation)

    async def list_messages(
        self,
        user: User,
        conversation_id: int,
        limit: int = 20,
        before_id: int | None = None,
    ) -> MessageListResponse:
        conversation = await self.conversation_repo.get_by_id_and_user(
            conversation_id, user.id
        )
        if conversation is None:
            raise ConversationNotFoundError("Conversation not found.")

        items, has_more = await self.message_repo.get_paginated_by_conversation(
            conversation.id, limit=limit, before_id=before_id
        )
        return MessageListResponse(
            items=[MessageResponse.model_validate(m) for m in items],
            has_more=has_more,
        )

    async def send_message(
        self, user: User, payload: ChatRequest
    ) -> ChatResponse:
        needs_title = False
        if payload.conversation_id is None:
            conversation = await self.conversation_repo.create(
                user.id, title="New chat"
            )
            needs_title = True
        else:
            conversation = await self.conversation_repo.get_by_id_and_user(
                payload.conversation_id, user.id
            )
            if conversation is None:
                raise ConversationNotFoundError("Conversation not found.")
            if not conversation.title or conversation.title == "New chat":
                needs_title = True

        now = datetime.now(timezone.utc)
        tier_name = user.subscription or "free"
        user_role = await self.user_role_repo.get_by_role(tier_name)

        user_limit = None
        if user_role is not None:
            conv_limit = user_role.conversation_message_limit
            daily_limit = user_role.daily_message_limit

            current_conv_count = await self.message_repo.count_user_messages(
                conversation.id
            )
            if current_conv_count >= conv_limit:
                raise MessageLimitExceededError(
                    f"Conversation limit of {conv_limit} user messages "
                    f"reached for {tier_name} role."
                )

            user_limit = await self.subscription_repo.get_or_create_user_limit(
                user.id, now
            )
            if user_limit.last_reset_at.date() < now.date():
                await self.subscription_repo.reset_user_limit(user_limit, now)
            if user_limit.message_count >= daily_limit:
                raise MessageLimitExceededError(
                    f"Daily message limit of {daily_limit} messages reached "
                    f"for {tier_name} role."
                )

            remaining = min(
                conv_limit - (current_conv_count + 1),
                daily_limit - (user_limit.message_count + 1),
            )
        else:
            tier = await self.subscription_repo.get_tier_by_name(tier_name)
            if tier is not None:
                message_limit = tier.message_limit
                limit_period = tier.limit_period
            else:
                message_limit, limit_period = DEFAULT_TIER_LIMITS.get(
                    tier_name, (8, "per_conversation")
                )

            if limit_period == "per_conversation":
                current_count = await self.message_repo.count_user_messages(
                    conversation.id
                )
                if current_count >= message_limit:
                    raise MessageLimitExceededError(
                        f"Free tier limit of {message_limit} user messages per "
                        "conversation reached."
                    )
                remaining = message_limit - (current_count + 1)
            else:
                user_limit = (
                    await self.subscription_repo.get_or_create_user_limit(
                        user.id, now
                    )
                )
                if user_limit.last_reset_at.date() < now.date():
                    await self.subscription_repo.reset_user_limit(
                        user_limit, now
                    )
                if user_limit.message_count >= message_limit:
                    raise MessageLimitExceededError(
                        f"Daily message limit of {message_limit} messages "
                        f"reached for {tier_name} tier."
                    )
                remaining = message_limit - (user_limit.message_count + 1)

        memories = await self.memory_repo.get_relevant_memories(
            user.id, payload.message
        )
        memory_texts = [m.memory for m in memories]

        # RAG: retrieve document chunks if this conversation has uploaded files
        rag_chunks: list[dict[str, str]] = []
        target_document_id = payload.document_id
        total_chunks = await self.document_repo.count_chunks_by_conversation(
            user.id, conversation.id, document_id=target_document_id
        )
        if total_chunks > 0:
            # For small documents, send all chunks in order so holistic prompts
            # ("rate the 1st essay", "compare both essays") see the full text.
            if total_chunks <= 25:
                matches = await self.document_repo.get_all_chunks_by_conversation(
                    user_id=user.id,
                    conversation_id=conversation.id,
                    document_id=target_document_id,
                )
            else:
                from app.api.documents.controller import _embedding_service

                query_vectors = await _embedding_service.embed_texts(
                    [payload.message]
                )
                matches = (
                    await self.document_repo.search_similar_chunks(
                        user_id=user.id,
                        conversation_id=conversation.id,
                        query_embedding=query_vectors[0],
                        limit=12,
                        document_id=target_document_id,
                    )
                    if query_vectors
                    else []
                )

            rag_chunks = [
                {
                    "document_id": str(chunk.document_id),
                    "file_name": file_name,
                    "chunk_index": str(chunk.chunk_index),
                    "content": chunk.content,
                }
                for chunk, file_name in matches
            ]

        previous_messages = await self.message_repo.get_by_conversation(
            conversation.id
        )
        history = [
            {"role": m.role, "content": m.content} for m in previous_messages
        ]

        if needs_title:
            conversation.title = await self.llm_service.generate_title(
                payload.message
            )

        reply = await self.llm_service.generate_reply(
            history=history,
            user_message=payload.message,
            memories=memory_texts,
            document_chunks=rag_chunks,
        )

        max_reply_characters = (
            user_role.max_reply_characters
            if user_role is not None
            else DEFAULT_MAX_REPLY_CHARACTERS.get(tier_name, 1500)
        )
        if max_reply_characters is not None and len(reply) > max_reply_characters:
            reply = reply[:max_reply_characters]

        user_msg = await self.message_repo.create(
            conversation.id, "user", payload.message
        )
        assistant_msg = await self.message_repo.create(
            conversation.id, "assistant", reply
        )

        conversation.updated_at = now

        if user_limit is not None:
            await self.subscription_repo.increment_user_limit(user_limit)

        existing_memory_records = await self.memory_repo.list_by_user(user.id)
        existing_memory_texts = [m.memory for m in existing_memory_records]
        max_memories = (
            user_role.max_long_memories
            if user_role is not None
            else DEFAULT_MAX_LONG_MEMORIES.get(tier_name, 8)
        )
        if len(existing_memory_records) < max_memories:
            important_memory = await self.llm_service.extract_important_memory(
                payload.message,
                reply,
                existing_memories=existing_memory_texts,
            )
            if important_memory and not is_duplicate_memory(
                important_memory, existing_memory_texts
            ):
                await self.memory_repo.create(
                    user_id=user.id,
                    memory=important_memory,
                    memory_type="conversation",
                    source=f"conversation:{conversation.id}",
                    importance=3,
                )

        await self.db.commit()

        return ChatResponse(
            conversation_id=conversation.id,
            user_message_id=user_msg.id,
            assistant_message_id=assistant_msg.id,
            reply=reply,
            title=conversation.title,
            remaining_messages=remaining,
        )
