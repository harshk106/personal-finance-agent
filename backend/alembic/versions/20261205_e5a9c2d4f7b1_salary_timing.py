"""When salary counts, and until which month the entered amount holds.

Revision ID: e5a9c2d4f7b1
Revises: d4b7e2a9c1f0
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.engine import make_url

from alembic import op
from app.core.config import get_settings

revision: str = "e5a9c2d4f7b1"
down_revision: str | None = "d4b7e2a9c1f0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_USER_COLUMNS = "salary_next_month, salary_until"


def upgrade() -> None:
    role = make_url(get_settings().database_url).username
    op.add_column(
        "users",
        sa.Column("salary_next_month", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("users", sa.Column("salary_until", sa.Date(), nullable=True))
    # INSERT too: the ORM may name every column when it creates a user.
    op.execute(f"GRANT INSERT ({_USER_COLUMNS}), UPDATE ({_USER_COLUMNS}) ON users TO {role}")


def downgrade() -> None:
    op.drop_column("users", "salary_until")
    op.drop_column("users", "salary_next_month")
