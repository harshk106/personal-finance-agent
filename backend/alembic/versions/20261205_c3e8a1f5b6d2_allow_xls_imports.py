"""Allow old Excel (.xls) statement imports.

Revision ID: c3e8a1f5b6d2
Revises: 9b1f4c7a2d10
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

revision: str = "c3e8a1f5b6d2"
down_revision: str | None = "9b1f4c7a2d10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NAME = "ck_import_jobs_file_type"


def _allow(types: str) -> None:
    op.drop_constraint(op.f(_NAME), "import_jobs", type_="check")
    op.create_check_constraint(op.f(_NAME), "import_jobs", f"file_type IN ({types})")


def upgrade() -> None:
    _allow("'CSV', 'XLSX', 'XLS', 'PDF'")


def downgrade() -> None:
    op.execute("UPDATE import_jobs SET file_type = 'XLSX' WHERE file_type = 'XLS'")
    _allow("'CSV', 'XLSX', 'PDF'")
