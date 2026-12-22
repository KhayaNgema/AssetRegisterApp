from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class AssetAttribute(Base):
    __tablename__ = "asset_attributes"

    __table_args__ = (
        UniqueConstraint(
            "asset_id",
            "attribute_definition_id",
            name="uq_asset_attribute"
        ),
    )

    asset_attribute_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    asset_id: Mapped[int] = mapped_column(
        ForeignKey("assets.asset_id"),
        nullable=False
    )

    attribute_definition_id: Mapped[int] = mapped_column(
        ForeignKey("attribute_definitions.attribute_definition_id"),
        nullable=False
    )

    value_text: Mapped[str | None] = mapped_column(
        String(1000),
        nullable=True
    )

    value_number: Mapped[Decimal | None] = mapped_column(
        Numeric(15, 4),
        nullable=True
    )

    value_boolean: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True
    )

    value_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    asset: Mapped["Asset"] = relationship(
        back_populates="attributes"
    )

    attribute_definition: Mapped["AttributeDefinition"] = relationship(
        back_populates="asset_values"
    )