from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.subscription import SubscriptionTier, UserMessageLimit


class SubscriptionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_tier_by_name(self, name: str) -> SubscriptionTier | None:
        result = await self.db.execute(
            select(SubscriptionTier).where(SubscriptionTier.name == name)
        )
        return result.scalar_one_or_none()

    async def get_or_create_user_limit(
        self, user_id: int, now: datetime
    ) -> UserMessageLimit:
        result = await self.db.execute(
            select(UserMessageLimit).where(UserMessageLimit.user_id == user_id)
        )
        user_limit = result.scalar_one_or_none()
        if user_limit is None:
            user_limit = UserMessageLimit(
                user_id=user_id,
                message_count=0,
                last_reset_at=now,
            )
            self.db.add(user_limit)
            await self.db.flush()
        return user_limit

    async def reset_user_limit(
        self, user_limit: UserMessageLimit, now: datetime
    ) -> UserMessageLimit:
        user_limit.message_count = 0
        user_limit.last_reset_at = now
        await self.db.flush()
        return user_limit

    async def increment_user_limit(
        self, user_limit: UserMessageLimit
    ) -> UserMessageLimit:
        user_limit.message_count += 1
        await self.db.flush()
        return user_limit
