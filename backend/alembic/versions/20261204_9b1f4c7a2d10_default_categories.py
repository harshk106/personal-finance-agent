"""default categories

Revision ID: 9b1f4c7a2d10
Revises: 31231d06104a
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "9b1f4c7a2d10"
down_revision: str | Sequence[str] | None = "31231d06104a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A snapshot on purpose: later changes to the defaults need their own migration.
DEFAULTS = {
    "EXPENSE": (
        "Food & Dining", "Groceries", "Transport", "Travel", "Shopping", "Bills & Utilities",
        "Rent", "Health", "Education", "Entertainment", "Cash Withdrawal", "Fees & Charges",
    ),
    "INCOME": ("Salary", "Interest", "Other Income"),
    "TRANSFER": ("Own Account Transfer", "Credit Card Payment", "Investments"),
}  # fmt: skip


def upgrade() -> None:
    insert = sa.text("INSERT INTO categories (name, category_type) VALUES (:name, :type)")
    for category_type, names in DEFAULTS.items():
        for name in names:
            op.execute(insert.bindparams(name=name, type=category_type))


def downgrade() -> None:
    delete = sa.text("DELETE FROM categories WHERE user_id IS NULL AND name = :name")
    for names in DEFAULTS.values():
        for name in names:
            op.execute(delete.bindparams(name=name))
