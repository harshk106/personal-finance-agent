"""Turn an uploaded statement into transactions. Safe to repeat: duplicates are skipped."""

import hashlib
import uuid
from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ingestion.fingerprint import fingerprints, normalise_text
from app.ingestion.parser import parse_statement
from app.models import Category, ImportJob, Transaction
from app.services import accounts, audit
from app.services.categorisation import classify

_MAX_REPORTED_ERRORS = 50


def import_statement(
    db: Session, user_id: uuid.UUID, account_id: uuid.UUID, file_name: str, content: bytes
) -> ImportJob:
    """Parse and store a statement. The file itself is not kept."""
    account = accounts.get_account(db, user_id, account_id)
    statement = parse_statement(file_name, content)
    defaults = select(Category.name, Category.id).where(Category.user_id.is_(None))
    system = {name: key for name, key in db.execute(defaults)}

    job = ImportJob(
        user_id=user_id,
        account_id=account.id,
        file_name=file_name,
        file_type=statement.file_type,
        file_sha256=hashlib.sha256(content).hexdigest(),
        status="PROCESSING",
    )
    db.add(job)
    db.flush()

    values = []
    identities = fingerprints(account.id, statement.rows)
    for row, fingerprint in zip(statement.rows, identities, strict=True):
        found = classify(row.raw_description, row.direction, account.account_type)
        category_id = system.get(found.category) if found.category else None
        values.append(
            {
                "user_id": user_id,
                "account_id": account.id,
                "import_id": job.id,
                "category_id": category_id,
                "transaction_date": row.transaction_date,
                "amount": row.amount,
                "currency": account.currency,
                "direction": row.direction,
                "transaction_type": found.transaction_type,
                "raw_description": row.raw_description,
                "description": normalise_text(row.raw_description),
                "source_reference": row.reference,
                "fingerprint": fingerprint,
                "categorisation_source": "RULE" if category_id else None,
            }
        )

    inserted = 0
    if values:
        add_new = (
            insert(Transaction)
            .on_conflict_do_nothing(index_elements=["user_id", "account_id", "fingerprint"])
            .returning(Transaction.id)
        )
        inserted = len(db.execute(add_new, values).all())

    job.successful_rows = inserted
    job.duplicate_rows = len(values) - inserted
    job.failed_rows = len(statement.errors)
    job.total_rows = len(values) + len(statement.errors)
    job.status = "COMPLETED" if values else "FAILED"
    job.completed_at = datetime.now(UTC)
    if statement.errors:
        # Row numbers and reasons only: no statement contents.
        job.error_report = {"rows": [asdict(e) for e in statement.errors[:_MAX_REPORTED_ERRORS]]}
    counts = {"imported": inserted, "duplicates": job.duplicate_rows, "failed": job.failed_rows}
    audit.record(db, user_id, "import.completed", "import_job", job.id, counts)
    db.commit()
    db.refresh(job)
    return job


def list_imports(db: Session, user_id: uuid.UUID) -> list[ImportJob]:
    query = select(ImportJob).where(ImportJob.user_id == user_id)
    return list(db.scalars(query.order_by(ImportJob.created_at.desc()).limit(20)))
