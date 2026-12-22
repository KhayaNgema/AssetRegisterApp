
"""Fix reminder submission history column."""

from alembic import op
import sqlalchemy as sa


revision = "REPLACE_WITH_NEW_GENERATED_REVISION"
down_revision = "3416819eec8a"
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


# ROLLBACK DATABASE
def downgrade() -> None:

    op.drop_constraint(
        "fk_reminder_logs_submission_history",
        "reminder_logs",
        type_="foreignkey"
    )

    op.drop_column(
        "reminder_logs",
        "submission_history_id"
    )
