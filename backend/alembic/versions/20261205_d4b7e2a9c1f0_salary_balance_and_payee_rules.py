"""Monthly salary, bank balance and remembered payee categories.

Revision ID: d4b7e2a9c1f0
Revises: c3e8a1f5b6d2
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.engine import make_url

from alembic import op
from app.core.config import get_settings

revision: str = "d4b7e2a9c1f0"
down_revision: str | None = "c3e8a1f5b6d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CURRENT_USER_ID = "NULLIF(current_setting('app.current_user_id', true), '')::uuid"
_USER_COLUMNS = "monthly_salary, bank_balance, bank_balance_on"


def _money(name: str) -> sa.Column:
    return sa.Column(name, sa.Numeric(18, 2), nullable=True)


def upgrade() -> None:
    role = make_url(get_settings().database_url).username
    op.add_column("users", _money("monthly_salary"))
    op.add_column("users", _money("bank_balance"))
    op.add_column("users", sa.Column("bank_balance_on", sa.Date(), nullable=True))
    op.create_check_constraint(op.f("ck_users_salary_positive"), "users", "monthly_salary > 0")
    # INSERT too: the ORM names every column when it creates a user.
    op.execute(f"GRANT INSERT ({_USER_COLUMNS}), UPDATE ({_USER_COLUMNS}) ON users TO {role}")
    op.add_column("import_jobs", _money("closing_balance"))
    op.add_column("import_jobs", sa.Column("closing_balance_on", sa.Date(), nullable=True))

    stamp = sa.DateTime(timezone=True)
    op.create_table(
        "payee_rules",
        sa.Column("payee_key", sa.Text(), nullable=False),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("updated_at", stamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("created_at", stamp, server_default=sa.text("now()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "direction IN ('CREDIT', 'DEBIT')", name=op.f("ck_payee_rules_direction")
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_payee_rules_category_id_categories"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_payee_rules_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_payee_rules")),
        sa.UniqueConstraint(
            "user_id",
            "payee_key",
            "direction",
            name=op.f("uq_payee_rules_user_id_payee_key_direction"),
        ),
    )
    own = f"user_id = {_CURRENT_USER_ID}"
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON payee_rules TO {role}")
    op.execute("ALTER TABLE payee_rules ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE payee_rules FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY user_isolation ON payee_rules USING ({own}) WITH CHECK ({own})")
    op.execute(
        "CREATE TRIGGER payee_rules_category_owner BEFORE INSERT OR UPDATE ON payee_rules "
        "FOR EACH ROW EXECUTE FUNCTION check_category_owner('category_id')"
    )


def downgrade() -> None:
    op.drop_table("payee_rules")
    op.drop_column("import_jobs", "closing_balance_on")
    op.drop_column("import_jobs", "closing_balance")
    op.drop_constraint(op.f("ck_users_salary_positive"), "users", type_="check")
    op.drop_column("users", "bank_balance_on")
    op.drop_column("users", "bank_balance")
    op.drop_column("users", "monthly_salary")
