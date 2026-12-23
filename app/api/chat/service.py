from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.user import User
from app.database.repositories.conversation_repository import (
    ConversationRepository,
)
from app.database.repositories.memory_repository import MemoryRepository
from app.database.repositories.message_repository import MessageRepository
from app.database.repositories.subscription_repository import (
    SubscriptionRepository,
)
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.llm_service import LLMService

DEFAULT_TIER_LIMITS = {
    "free": (8, "per_conversation"),
    "tier-1": (20, "daily"),
    "tier-2": (50, "daily"),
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
        self.message_repo = MessageRepository(db)
        self.memory_repo = MemoryRepository(db)
        self.subscription_repo = SubscriptionRepository(db)

    async def send_message(
        self, user: User, payload: ChatRequest
    ) -> ChatResponse:
        conversation = await self.conversation_repo.get_by_id_and_user(
            payload.conversation_id, user.id
        )
        if conversation is None:
            raise ConversationNotFoundError("Conversation not found.")

        now = datetime.now(timezone.utc)
        tier_name = user.subscription or "free"
        tier = await self.subscription_repo.get_tier_by_name(tier_name)
        if tier is not None:
            message_limit = tier.message_limit
            limit_period = tier.limit_period
        else:
            message_limit, limit_period = DEFAULT_TIER_LIMITS.get(
                tier_name, (8, "per_conversation")
            )

        user_limit = None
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
            user_limit = await self.subscription_repo.get_or_create_user_limit(
                user.id, now
            )
            if user_limit.last_reset_at.date() < now.date():
                await self.subscription_repo.reset_user_limit(user_limit, now)
            if user_limit.message_count >= message_limit:
                raise MessageLimitExceededError(
                    f"Daily message limit of {message_limit} messages reached "
                    f"for {tier_name} tier."
                )
            remaining = message_limit - (user_limit.message_count + 1)

        memories = await self.memory_repo.get_relevant_memories(
            user.id, payload.message
        )
        memory_texts = [m.memory for m in memories]

        previous_messages = await self.message_repo.get_by_conversation(
            conversation.id
        )
        history = [
            {"role": m.role, "content": m.content} for m in previous_messages
        ]

        reply = await self.llm_service.generate_reply(
            history=history,
            user_message=payload.message,
            memories=memory_texts,
        )

        user_msg = await self.message_repo.create(
            conversation.id, "user", payload.message
        )
        assistant_msg = await self.message_repo.create(
            conversation.id, "assistant", reply
        )

        if user_limit is not None:
            await self.subscription_repo.increment_user_limit(user_limit)

        important_memory = await self.llm_service.extract_important_memory(
            payload.message, reply
        )
        if important_memory:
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
            remaining_messages=remaining,
        )
