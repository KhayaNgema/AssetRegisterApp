from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    username: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    firstname: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    lastname: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(150),
        unique=True,
        nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.role_id"),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    role: Mapped["Role"] = relationship(
        back_populates="users"
    )

    captured_assets: Mapped[list["Asset"]] = relationship(
        back_populates="captured_by",
        foreign_keys="Asset.created_by_user_id"
    )

    assigned_assets: Mapped[list["Asset"]] = relationship(
        back_populates="assigned_user",
        foreign_keys="Asset.assigned_user_id"
    )

    approval_actions: Mapped[list["ApprovalHistory"]] = relationship(
        back_populates="performed_by"
    )