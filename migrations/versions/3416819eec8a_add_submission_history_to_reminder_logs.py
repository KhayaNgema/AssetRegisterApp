
"""Add submission history to reminder logs."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision = "3416819eec8a"
down_revision = "c66ba37ee21c"
branch_labels = None
depends_on = None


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
        "uq_asset_submission_period",
        "reminder_logs",
        [
            "asset_id",
            "submission_history_id",
            "period_start"
        ]
    )


# ROLLBACK DATABASE
def downgrade() -> None:

    op.drop_constraint(
        "uq_asset_submission_period",
        "reminder_logs",
        type_="unique"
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

    op.create_unique_constraint(
        "uq_asset_reminder_period",
        "reminder_logs",
        ["asset_id", "period_start"]
    )
