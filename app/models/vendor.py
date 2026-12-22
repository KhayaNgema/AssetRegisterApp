from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Vendor(Base):
    __tablename__ = "vendors"

    vendor_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    vendor_name: Mapped[str] = mapped_column(
        String(150),
        unique=True,
        nullable=False
    )

    contact_person: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    phone_number: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    email_address: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    assets: Mapped[list["Asset"]] = relationship(
        back_populates="vendor"
    )