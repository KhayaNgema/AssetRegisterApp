from sqlalchemy import (
    Boolean,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class AttributeDefinition(Base):
    __tablename__ = "attribute_definitions"

    __table_args__ = (
        UniqueConstraint(
            "asset_type_id",
            "attribute_key",
            name="uq_attribute_type_key"
        ),
    )

    attribute_definition_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    asset_type_id: Mapped[int] = mapped_column(
        ForeignKey("asset_types.asset_type_id"),
        nullable=False
    )

    attribute_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    attribute_key: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    data_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    is_required: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    options: Mapped[list | None] = mapped_column(
        JSONB,
        nullable=True
    )

    validation_rules: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True
    )

    sort_order: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    asset_type: Mapped["AssetType"] = relationship(
        back_populates="attribute_definitions"
    )

    asset_values: Mapped[list["AssetAttribute"]] = relationship(
        back_populates="attribute_definition"
    )