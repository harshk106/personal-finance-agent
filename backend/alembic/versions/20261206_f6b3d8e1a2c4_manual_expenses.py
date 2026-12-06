"""Expenses the user adds by hand.

Revision ID: f6b3d8e1a2c4
Revises: e5a9c2d4f7b1
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f6b3d8e1a2c4"
down_revision: str | None = "e5a9c2d4f7b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FLAGS = ("paid_from_cash", "match_dismissed", "merged_with_entry")


def upgrade() -> None:
    for name in _FLAGS:
        op.add_column(
            "transactions",
            sa.Column(name, sa.Boolean(), server_default=sa.false(), nullable=False),
        )


def downgrade() -> None:
    for name in reversed(_FLAGS):
        op.drop_column("transactions", name)
