"""Create branches table

Revision ID: ed5907b14839
Revises: 2f755f62185b
Create Date: 2026-12-21 18:55:57.163585

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ed5907b14839'
down_revision: Union[str, Sequence[str], None] = '2f755f62185b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "branches",
        sa.Column("branch_id", sa.Integer(), nullable=False),
        sa.Column("branch_name", sa.String(length=100), nullable=False),
        sa.Column("branch_code", sa.String(length=10), nullable=False),
        sa.Column("branch_address", sa.String(length=150), nullable=False),
        sa.PrimaryKeyConstraint("branch_id"),
        sa.UniqueConstraint("branch_name"),
        sa.UniqueConstraint("branch_code")
    )

    op.create_index(
        "ix_branches_branch_id",
        "branches",
        ["branch_id"],
        unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_branches_branch_id", table_name="branches")
    op.drop_table("branches")