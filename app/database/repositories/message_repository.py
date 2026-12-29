from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.message import Message


class MessageRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_conversation(
        self, conversation_id: int, limit: int = 50
    ) -> list[Message]:
        result = await self.db.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_paginated_by_conversation(
        self,
        conversation_id: int,
        limit: int = 20,
        before_id: int | None = None,
    ) -> tuple[list[Message], bool]:
        query = select(Message).where(
            Message.conversation_id == conversation_id
        )
        if before_id is not None:
            query = query.where(Message.id < before_id)

        result = await self.db.execute(
            query.order_by(Message.id.desc()).limit(limit + 1)
        )
        rows = list(result.scalars().all())
        has_more = len(rows) > limit
        items = list(reversed(rows[:limit]))
        return items, has_more

    async def count_user_messages(self, conversation_id: int) -> int:
        result = await self.db.execute(
            select(func.count(Message.id)).where(
                Message.conversation_id == conversation_id,
                Message.role == "user",
            )
        )
        return int(result.scalar_one() or 0)

    async def create(
        self, conversation_id: int, role: str, content: str
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
        )
        self.db.add(message)
        await self.db.flush()
        return message
