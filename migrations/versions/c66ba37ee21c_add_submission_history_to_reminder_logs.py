
"""Add submission history to reminder logs

Revision ID: c66ba37ee21c
Revises: e5d8d1d890cb
Create Date: 2026-12-22 01:20:36.519863
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c66ba37ee21c"
down_revision: Union[str, Sequence[str], None] = "e5d8d1d890cb"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# UPGRADE DATABASE
def upgrade() -> None:

    op.add_column(
        "reminder_logs",
        sa.Column(
            "submission_history_id",
            sa.Integer(),
            nullable=True
        )
    )

    op.create_foreign_key(
        "fk_reminder_logs_submission_history",
        "reminder_logs",
        "approval_history",
        ["submission_history_id"],
        ["approval_history_id"]
    )

    op.drop_constraint(
        "uq_asset_reminder_period",
        "reminder_logs",
        type_="unique"
    )

    op.create_unique_constraint(
        "uq_asset_submission_reminder_period",
        "reminder_logs",
        [
            "asset_id",
            "submission_history_id",
            "period_start"
        ]
    )


# DOWNGRADE DATABASE
def downgrade() -> None:

    op.drop_constraint(
        "uq_asset_submission_reminder_period",
        "reminder_logs",
        type_="unique"
    )

    op.create_unique_constraint(
        "uq_asset_reminder_period",
        "reminder_logs",
        ["asset_id", "period_start"]
    )

    op.drop_constraint(
        "fk_reminder_logs_submission_history",
        "reminder_logs",
        type_="foreignkey"
    )

    op.drop_column(
        "reminder_logs",
        "submission_history_id"
    )
