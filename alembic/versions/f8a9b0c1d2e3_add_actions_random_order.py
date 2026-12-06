"""account_settings.actions_random_order: add the missing revision

Revision ID: f8a9b0c1d2e3
Revises: e7f8a9b0c1d2
Create Date: 2026-12-06

The model had this column since commit cbf1809, but no revision created it.
Production got it from scripts/add_actions_random_order.py. A new database from
`alembic upgrade head` did not have it. IF NOT EXISTS makes this revision safe on
production, where the column already exists.
"""
from alembic import op

revision = 'f8a9b0c1d2e3'
down_revision = 'e7f8a9b0c1d2'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE account_settings "
        "ADD COLUMN IF NOT EXISTS actions_random_order BOOLEAN DEFAULT FALSE"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE account_settings DROP COLUMN IF EXISTS actions_random_order")
