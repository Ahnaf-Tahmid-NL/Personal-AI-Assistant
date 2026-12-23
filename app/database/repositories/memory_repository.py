from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.memory import LongMemory


class MemoryRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_relevant_memories(
        self, user_id: int, query: str, limit: int = 5
    ) -> list[LongMemory]:
        keywords = [
            word.strip(".,!?;:\"'()[]{}")
            for word in query.split()
            if len(word.strip(".,!?;:\"'()[]{}")) >= 3
        ]

        stmt = select(LongMemory).where(
            LongMemory.user_id == user_id,
            LongMemory.is_active.is_(True),
        )

        if keywords:
            filters = [
                LongMemory.memory.ilike(f"%{kw}%") for kw in keywords[:8]
            ]
            stmt = stmt.where(or_(*filters))

        stmt = stmt.order_by(
            LongMemory.importance.desc().nullslast(),
            LongMemory.created_at.desc(),
        ).limit(limit)

        result = await self.db.execute(stmt)
        memories = list(result.scalars().all())

        # Fallback to top important memories if keyword search returned none
        if not memories and keywords:
            fallback_stmt = (
                select(LongMemory)
                .where(
                    LongMemory.user_id == user_id,
                    LongMemory.is_active.is_(True),
                )
                .order_by(
                    LongMemory.importance.desc().nullslast(),
                    LongMemory.created_at.desc(),
                )
                .limit(limit)
            )
            fallback_result = await self.db.execute(fallback_stmt)
            memories = list(fallback_result.scalars().all())

        return memories

    async def create(
        self,
        user_id: int,
        memory: str,
        memory_type: str | None = None,
        source: str | None = None,
        importance: int | None = None,
    ) -> LongMemory:
        record = LongMemory(
            user_id=user_id,
            memory=memory,
            memory_type=memory_type,
            source=source,
            importance=importance,
        )
        self.db.add(record)
        await self.db.flush()
        return record
