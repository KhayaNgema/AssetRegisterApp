
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class ReminderLog(Base):
    __tablename__ = "reminder_logs"

    __table_args__ = (
        UniqueConstraint(
            "asset_id",
            "submission_history_id",
            "period_start",
            name="uq_asset_submission_reminder_period"
        ),
    )

    reminder_log_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.asset_id"),
        nullable=False
    )

    submission_history_id: Mapped[int] = mapped_column(
        ForeignKey("approval_history.approval_history_id"),
        nullable=False
    )

    recipient_email: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    period_start: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    asset: Mapped["Asset"] = relationship(
        back_populates="reminder_logs"
    )

    submission_history: Mapped["ApprovalHistory"] = relationship()
