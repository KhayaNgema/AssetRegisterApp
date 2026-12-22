from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Branch(Base):
    __tablename__ = "branches"

    branch_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    branch_name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    branch_code: Mapped[str] = mapped_column(
        String(10),
        unique=True,
        nullable=False
    )

    branch_address: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    assets: Mapped[list["Asset"]] = relationship(
        back_populates="branch"
    )