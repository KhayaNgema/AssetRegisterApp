from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class AssetType(Base):
    __tablename__ = "asset_types"

    asset_type_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    type_name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    assets: Mapped[list["Asset"]] = relationship(
        back_populates="asset_type"
    )

    attribute_definitions: Mapped[list["AttributeDefinition"]] = relationship(
        back_populates="asset_type",
        cascade="all, delete-orphan"
    )