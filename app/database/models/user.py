
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.database.models.activity import Activity
    from app.database.models.agent_config import AgentRestriction, Policy
    from app.database.models.conversation import Conversation
    from app.database.models.memory import LongMemory
    from app.database.models.user_session import UserSession
    from app.database.models.user_type import UserType


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True
    )
    username: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True
    )
    password_hash: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    type_id: Mapped[int] = mapped_column(
        ForeignKey("user_types.id"), nullable=False
    )
    subscription: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default=text("'free'")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )

    user_type: Mapped["UserType"] = relationship(
        "UserType", back_populates="users"
    )

    sessions: Mapped[list["UserSession"]] = relationship(
        "UserSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    memories: Mapped[list["LongMemory"]] = relationship(
        "LongMemory",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation",
        back_populates="user",
        cascade="all, delete-orphan",
    )

    activities: Mapped[list["Activity"]] = relationship(
        "Activity", back_populates="user"
    )

    policies_created: Mapped[list["Policy"]] = relationship(
        "Policy",
        back_populates="creator",
        foreign_keys="Policy.created_by",
    )

    policies_updated: Mapped[list["Policy"]] = relationship(
        "Policy",
        back_populates="updater",
        foreign_keys="Policy.updated_by",
    )

    restrictions_created: Mapped[list["AgentRestriction"]] = relationship(
        "AgentRestriction",
        back_populates="creator",
        foreign_keys="AgentRestriction.created_by",
    )

    restrictions_updated: Mapped[list["AgentRestriction"]] = relationship(
        "AgentRestriction",
        back_populates="updater",
        foreign_keys="AgentRestriction.updated_by",
    )
