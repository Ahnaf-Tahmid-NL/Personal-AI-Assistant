import re
from difflib import SequenceMatcher

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.memory import LongMemory


def _normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", "", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def is_duplicate_memory(
    candidate: str, existing_memories: list[str]
) -> bool:
    """Return True if candidate is an exact or near-duplicate of any existing memory."""
    norm_candidate = _normalize_text(candidate)
    if not norm_candidate:
        return True
    candidate_tokens = set(norm_candidate.split())

    for existing in existing_memories:
        norm_existing = _normalize_text(existing)
        if not norm_existing:
            continue
        if norm_candidate == norm_existing:
            return True
        if SequenceMatcher(None, norm_candidate, norm_existing).ratio() >= 0.82:
            return True
        existing_tokens = set(norm_existing.split())
        if candidate_tokens and existing_tokens:
            overlap = len(candidate_tokens & existing_tokens) / len(
                candidate_tokens | existing_tokens
            )
            if overlap >= 0.75:
                return True
    return False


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

    async def count_by_user(self, user_id: int) -> int:
        result = await self.db.execute(
            select(func.count(LongMemory.id)).where(
                LongMemory.user_id == user_id,
                LongMemory.is_active.is_(True),
            )
        )
        return int(result.scalar_one())

    async def list_by_user(self, user_id: int) -> list[LongMemory]:
        result = await self.db.execute(
            select(LongMemory)
            .where(
                LongMemory.user_id == user_id,
                LongMemory.is_active.is_(True),
            )
            .order_by(LongMemory.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_by_id_and_user(
        self, memory_id: int, user_id: int
    ) -> LongMemory | None:
        result = await self.db.execute(
            select(LongMemory).where(
                LongMemory.id == memory_id,
                LongMemory.user_id == user_id,
                LongMemory.is_active.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def delete(self, record: LongMemory) -> None:
        record.is_active = False
        await self.db.flush()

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
