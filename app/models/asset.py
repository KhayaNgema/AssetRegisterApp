from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Asset(Base):
    __tablename__ = "assets"

    __table_args__ = (
        UniqueConstraint(
            "make",
            "serial_number",
            name="uq_asset_make_serial"
        ),
    )

    asset_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    asset_tag: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False
    )

    asset_type_id: Mapped[int] = mapped_column(
        ForeignKey("asset_types.asset_type_id"),
        nullable=False
    )

    make: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    model: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    serial_number: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True
    )

    branch_id: Mapped[int] = mapped_column(
        ForeignKey("branches.branch_id"),
        nullable=False
    )

    vendor_id: Mapped[int] = mapped_column(
        ForeignKey("vendors.vendor_id"),
        nullable=False
    )

    assigned_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=True
    )

    created_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=False
    )

    operational_status: Mapped[str] = mapped_column(
        String(30),
        default="in_stock",
        nullable=False
    )

    approval_status: Mapped[str] = mapped_column(
        String(30),
        default="draft",
        nullable=False
    )

    purchase_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    purchase_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    invoice_or_po_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    warranty_expiry: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    asset_type: Mapped["AssetType"] = relationship(
        back_populates="assets"
    )

    branch: Mapped["Branch"] = relationship(
        back_populates="assets"
    )

    vendor: Mapped["Vendor"] = relationship(
        back_populates="assets"
    )

    assigned_user: Mapped["User | None"] = relationship(
        back_populates="assigned_assets",
        foreign_keys=[assigned_user_id]
    )

    captured_by: Mapped["User"] = relationship(
        back_populates="captured_assets",
        foreign_keys=[created_by_user_id]
    )

    attributes: Mapped[list["AssetAttribute"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan"
    )

    approval_history: Mapped[list["ApprovalHistory"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan"
    )

    reminder_logs: Mapped[list["ReminderLog"]] = relationship(
        back_populates="asset",
        cascade="all, delete-orphan"
    )