"""authentication sessions and login lookup

Revision ID: 31231d06104a
Revises: ef8cfb347b4f
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.engine import make_url

from alembic import op
from app.core.config import get_settings

revision: str = "31231d06104a"
down_revision: str | Sequence[str] | None = "ef8cfb347b4f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auth_sessions",
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_auth_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_sessions")),
    )
    op.create_index(op.f("ix_auth_sessions_user_id"), "auth_sessions", ["user_id"], unique=False)
    role = make_url(get_settings().database_url).username
    op.execute(f"GRANT SELECT, INSERT, DELETE ON auth_sessions TO {role}")
    op.execute("ALTER TABLE auth_sessions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE auth_sessions FORCE ROW LEVEL SECURITY")
    own = "user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid"
    op.execute(f"CREATE POLICY user_isolation ON auth_sessions USING ({own}) WITH CHECK ({own})")

    # Login must look a user up by email before any user is set. This returns only what password
    # verification needs, for one exact email. It runs as the migration owner, which must be able
    # to bypass RLS (a superuser or BYPASSRLS role), or it will find nothing.
    op.execute("""
        CREATE FUNCTION find_login(login_email text)
        RETURNS TABLE (user_id uuid, password_hash text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
        AS $$ SELECT u.id, u.password_hash FROM public.users u WHERE u.email = login_email $$
    """)
    op.execute("REVOKE ALL ON FUNCTION find_login(text) FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION find_login(text) TO {role}")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_login(text)")
    op.drop_index(op.f("ix_auth_sessions_user_id"), table_name="auth_sessions")
    op.drop_table("auth_sessions")
