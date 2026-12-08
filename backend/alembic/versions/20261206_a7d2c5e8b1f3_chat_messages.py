"""The assistant conversation.

Revision ID: a7d2c5e8b1f3
Revises: f6b3d8e1a2c4
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.engine import make_url

from alembic import op
from app.core.config import get_settings

revision: str = "a7d2c5e8b1f3"
down_revision: str | None = "f6b3d8e1a2c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CURRENT_USER_ID = "NULLIF(current_setting('app.current_user_id', true), '')::uuid"


def upgrade() -> None:
    role = make_url(get_settings().database_url).username
    op.create_table(
        "chat_messages",
        sa.Column("seq", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources", postgresql.JSONB(), nullable=True),
        sa.Column("unverified", postgresql.JSONB(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant')", name=op.f("ck_chat_messages_role")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_chat_messages_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_messages")),
        sa.UniqueConstraint("seq", name=op.f("uq_chat_messages_seq")),
    )
    op.create_index(op.f("ix_chat_messages_user_id_seq"), "chat_messages", ["user_id", "seq"])
    own = f"user_id = {_CURRENT_USER_ID}"
    op.execute(f"GRANT SELECT, INSERT, DELETE ON chat_messages TO {role}")
    op.execute("ALTER TABLE chat_messages ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE chat_messages FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY user_isolation ON chat_messages USING ({own}) WITH CHECK ({own})")


def downgrade() -> None:
    op.drop_table("chat_messages")
