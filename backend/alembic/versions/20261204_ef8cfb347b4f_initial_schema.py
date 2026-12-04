"""initial schema: core tables, application role and Row-Level Security

Revision ID: ef8cfb347b4f
Revises:
Create Date: 2026-12-04
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.engine import make_url

from alembic import op
from app.core.config import get_settings

revision: str = "ef8cfb347b4f"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The user set for the current transaction. NULL when unset, so policies match no rows.
CURRENT_USER_ID = "NULLIF(current_setting('app.current_user_id', true), '')::uuid"

# Tables whose rows belong to exactly one user, with the column that identifies the owner.
OWNED_TABLES = {
    "users": "id",
    "financial_accounts": "user_id",
    "import_jobs": "user_id",
    "transactions": "user_id",
    "audit_events": "user_id",
}

# `users.role` is deliberately absent, so the application cannot make anyone an admin.
USER_COLUMNS = "email, password_hash, full_name, phone_number, phone_verified_at"


def _create_app_role() -> str:
    """Create the restricted role named in DATABASE_URL, if the cluster does not have it."""
    url = make_url(get_settings().database_url)
    name, password = url.username, url.password
    if not name or not re.fullmatch(r"[a-z_][a-z0-9_]*", name) or not password:
        raise RuntimeError("DATABASE_URL needs a lower-case role name and a password.")

    bind = op.get_bind()
    role = bind.execute(
        sa.text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = :name"),
        {"name": name},
    ).one_or_none()
    if role is None:
        statement = bind.execute(
            sa.text(
                "SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                "NOBYPASSRLS PASSWORD %L', CAST(:name AS text), CAST(:password AS text))"
            ),
            {"name": name, "password": password},
        ).scalar_one()
        bind.execute(sa.text(statement.replace(":", r"\:")))
    elif role[0]:
        raise RuntimeError(
            f"Role {name!r} bypasses Row-Level Security. DATABASE_URL must use a restricted role."
        )
    return name


def _apply_security() -> None:
    role = _create_app_role()
    op.execute(f"GRANT USAGE ON SCHEMA public TO {role}")
    for table in ("financial_accounts", "categories", "import_jobs", "transactions"):
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO {role}")
    op.execute(f"GRANT SELECT, INSERT ON audit_events TO {role}")
    op.execute(f"GRANT SELECT, DELETE ON users TO {role}")
    op.execute(f"GRANT INSERT (id, {USER_COLUMNS}) ON users TO {role}")
    op.execute(f"GRANT UPDATE ({USER_COLUMNS}, updated_at) ON users TO {role}")

    for table in (*OWNED_TABLES, "categories"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")

    for table, column in OWNED_TABLES.items():
        own = f"{column} = {CURRENT_USER_ID}"
        op.execute(f"CREATE POLICY user_isolation ON {table} USING ({own}) WITH CHECK ({own})")

    # Categories: system defaults (user_id NULL) are readable by all and writable by none.
    own = f"user_id = {CURRENT_USER_ID}"
    op.execute(
        f"CREATE POLICY read_own_or_system ON categories FOR SELECT "
        f"USING (user_id IS NULL OR {own})"
    )
    op.execute(f"CREATE POLICY insert_own ON categories FOR INSERT WITH CHECK ({own})")
    op.execute(
        f"CREATE POLICY update_own ON categories FOR UPDATE USING ({own}) WITH CHECK ({own})"
    )
    op.execute(f"CREATE POLICY delete_own ON categories FOR DELETE USING ({own})")

    # Foreign key checks ignore RLS, and a composite key cannot express "own or system",
    # so a trigger stops rows from referencing another user's category.
    op.execute("""
        CREATE FUNCTION check_category_owner() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            referenced uuid := (to_jsonb(NEW) ->> TG_ARGV[0])::uuid;
        BEGIN
            IF referenced IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM public.categories c
                WHERE c.id = referenced AND (c.user_id IS NULL OR c.user_id = NEW.user_id)
            ) THEN
                RAISE EXCEPTION 'category is not available to this user'
                    USING ERRCODE = 'foreign_key_violation';
            END IF;
            RETURN NEW;
        END
        $$
    """)
    for table, column in (("transactions", "category_id"), ("categories", "parent_id")):
        op.execute(
            f"CREATE TRIGGER {table}_category_owner BEFORE INSERT OR UPDATE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION check_category_owner('{column}')"
        )


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=True),
        sa.Column("full_name", sa.Text(), nullable=True),
        sa.Column("phone_number", sa.Text(), nullable=True),
        sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("role", sa.Text(), server_default=sa.text("'USER'"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("role IN ('USER', 'ADMIN')", name=op.f("ck_users_role")),
        sa.CheckConstraint("email = lower(email)", name=op.f("ck_users_email_lowercase")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "audit_events",
        sa.Column("actor", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=True),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "actor IN ('USER', 'SYSTEM', 'ADMIN', 'AGENT')", name=op.f("ck_audit_events_actor")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_audit_events_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_events")),
    )
    op.create_index(
        op.f("ix_audit_events_user_id_created_at"),
        "audit_events",
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "categories",
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("category_type", sa.Text(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category_type IN ('EXPENSE', 'INCOME', 'TRANSFER')",
            name=op.f("ck_categories_category_type"),
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["categories.id"],
            name=op.f("fk_categories_parent_id_categories"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_categories_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_categories")),
        sa.UniqueConstraint(
            "user_id",
            "name",
            name=op.f("uq_categories_user_id_name"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_table(
        "financial_accounts",
        sa.Column("account_name", sa.Text(), nullable=False),
        sa.Column("account_type", sa.Text(), nullable=False),
        sa.Column("institution_name", sa.Text(), nullable=True),
        sa.Column("account_number_last4", sa.CHAR(length=4), nullable=True),
        sa.Column("currency", sa.CHAR(length=3), server_default=sa.text("'INR'"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "account_number_last4 ~ '^[0-9]{4}$'", name=op.f("ck_financial_accounts_last4_digits")
        ),
        sa.CheckConstraint(
            "account_type IN ('SAVINGS', 'CURRENT', 'CREDIT_CARD', 'WALLET', 'CASH')",
            name=op.f("ck_financial_accounts_account_type"),
        ),
        sa.CheckConstraint(
            "currency ~ '^[A-Z]{3}$'", name=op.f("ck_financial_accounts_currency_code")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_financial_accounts_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_accounts")),
        sa.UniqueConstraint("id", "user_id", name=op.f("uq_financial_accounts_id_user_id")),
    )
    op.create_index(
        op.f("ix_financial_accounts_user_id"), "financial_accounts", ["user_id"], unique=False
    )
    op.create_table(
        "import_jobs",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("file_name", sa.Text(), nullable=False),
        sa.Column("file_type", sa.Text(), nullable=False),
        sa.Column("file_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default=sa.text("'PENDING'"), nullable=False),
        sa.Column("total_rows", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("successful_rows", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("failed_rows", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("duplicate_rows", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error_report", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "file_type IN ('CSV', 'XLSX', 'PDF')", name=op.f("ck_import_jobs_file_type")
        ),
        sa.CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED')",
            name=op.f("ck_import_jobs_status"),
        ),
        sa.CheckConstraint(
            "total_rows >= 0 AND successful_rows >= 0 AND failed_rows >= 0 AND duplicate_rows >= 0",
            name=op.f("ck_import_jobs_row_counts"),
        ),
        sa.ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            name=op.f("fk_import_jobs_account_id_financial_accounts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_import_jobs_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_import_jobs")),
        sa.UniqueConstraint(
            "id", "user_id", "account_id", name=op.f("uq_import_jobs_id_user_id_account_id")
        ),
    )
    op.create_index(
        op.f("ix_import_jobs_user_id_file_sha256"),
        "import_jobs",
        ["user_id", "file_sha256"],
        unique=False,
    )
    op.create_table(
        "transactions",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("import_id", sa.Uuid(), nullable=True),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("transaction_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=False),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("transaction_type", sa.Text(), nullable=False),
        sa.Column("raw_description", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("merchant", sa.Text(), nullable=True),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("fingerprint", sa.CHAR(length=64), nullable=False),
        sa.Column("categorisation_source", sa.Text(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "categorisation_source IN ('RULE', 'MODEL', 'USER')",
            name=op.f("ck_transactions_categorisation_source"),
        ),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=op.f("ck_transactions_currency_code")),
        sa.CheckConstraint(
            "direction IN ('CREDIT', 'DEBIT')", name=op.f("ck_transactions_direction")
        ),
        sa.CheckConstraint(
            "transaction_type IN ('INCOME', 'EXPENSE', 'TRANSFER', 'REFUND', 'FEE')",
            name=op.f("ck_transactions_transaction_type"),
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_transactions_amount_positive")),
        sa.ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["financial_accounts.id", "financial_accounts.user_id"],
            name=op.f("fk_transactions_account_id_financial_accounts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_transactions_category_id_categories"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["import_id", "user_id", "account_id"],
            ["import_jobs.id", "import_jobs.user_id", "import_jobs.account_id"],
            name=op.f("fk_transactions_import_id_import_jobs"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_transactions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_transactions")),
        sa.UniqueConstraint(
            "user_id",
            "account_id",
            "fingerprint",
            name=op.f("uq_transactions_user_id_account_id_fingerprint"),
        ),
    )
    op.create_index(
        op.f("ix_transactions_user_id_category_id_transaction_date"),
        "transactions",
        ["user_id", "category_id", "transaction_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_transactions_user_id_transaction_date"),
        "transactions",
        ["user_id", "transaction_date"],
        unique=False,
    )
    _apply_security()


def downgrade() -> None:
    op.drop_index(op.f("ix_transactions_user_id_transaction_date"), table_name="transactions")
    op.drop_index(
        op.f("ix_transactions_user_id_category_id_transaction_date"), table_name="transactions"
    )
    op.drop_table("transactions")
    op.drop_index(op.f("ix_import_jobs_user_id_file_sha256"), table_name="import_jobs")
    op.drop_table("import_jobs")
    op.drop_index(op.f("ix_financial_accounts_user_id"), table_name="financial_accounts")
    op.drop_table("financial_accounts")
    op.drop_table("categories")
    op.drop_index(op.f("ix_audit_events_user_id_created_at"), table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_table("users")
    op.execute("DROP FUNCTION check_category_owner()")
    # The application role is cluster-wide and may serve other databases, so it stays.
