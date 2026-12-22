
from app.database.models.user import User
from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin


class LongMemory(Base, TimestampMixin):
    __tablename__ = "long_memories"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, index=True
    )
    memory: Mapped[str] = mapped_column(Text, nullable=False)
    memory_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    source: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    importance: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )

    user: Mapped["User"] = relationship(
        "User", back_populates="memories"
    )
