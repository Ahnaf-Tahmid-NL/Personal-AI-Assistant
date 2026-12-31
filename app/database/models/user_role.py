from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.database.models.user import User


class UserRole(Base):
    __tablename__ = "user_roles"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    role: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True
    )
    daily_message_limit: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    conversation_message_limit: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    max_reply_characters: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    max_long_memories: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    max_file_uploads_per_chat: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=True
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        onupdate=func.now(),
    )

    creator: Mapped["User | None"] = relationship(
        "User", foreign_keys=[created_by]
    )
    updater: Mapped["User | None"] = relationship(
        "User", foreign_keys=[updated_by]
    )
