"""Turn an uploaded statement into transactions. Safe to repeat: duplicates are skipped."""

import hashlib
import uuid
from dataclasses import asdict
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ingestion.fingerprint import fingerprints, normalise_text
from app.ingestion.parser import parse_statement
from app.models import Category, ImportJob, Transaction
from app.services import accounts, audit, payees
from app.services.categorisation import classify
from app.services.errors import Invalid, NotFound
from app.services.transactions import type_for

_MAX_REPORTED_ERRORS = 50


def import_statement(
    db: Session,
    user_id: uuid.UUID,
    file_name: str,
    content: bytes,
    account_id: uuid.UUID | None = None,
    source: accounts.Source | None = None,
) -> ImportJob:
    """Parse and store a statement. The file itself is not kept.

    Say where it goes with either an account or a source (bank or credit card).
    """
    if (account_id is None) == (source is None):
        raise Invalid("Choose either an account or the kind of statement")
    statement = parse_statement(file_name, content)
    account = (
        accounts.get_account(db, user_id, account_id)
        if account_id
        else accounts.default_account(db, user_id, source)
    )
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

    remembered = payees.chosen(db, user_id)
    values = []
    identities = fingerprints(account.id, statement.rows)
    for row, fingerprint in zip(statement.rows, identities, strict=True):
        found = classify(row.raw_description, row.direction, account.account_type)
        category_id = system.get(found.category) if found.category else None
        transaction_type = found.transaction_type
        key = payees.payee_key(row.raw_description)
        if mine := remembered.get((key, row.direction)):
            category_id, transaction_type = mine.id, type_for(row.direction, mine)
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
                "transaction_type": transaction_type,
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

    if statement.closing_balance and account.account_type != "CREDIT_CARD":
        job.closing_balance, job.closing_balance_on = statement.closing_balance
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


def undo_import(db: Session, user_id: uuid.UUID, import_id: uuid.UUID) -> None:
    """Delete an upload and the transactions it added, so the file can be uploaded again.

    Rows that a later overlapping upload skipped as duplicates belong to this one and go too.
    """
    owned = select(ImportJob).where(ImportJob.id == import_id, ImportJob.user_id == user_id)
    job = db.scalar(owned.with_for_update())
    if job is None:
        raise NotFound("Upload not found")
    added = delete(Transaction).where(
        Transaction.user_id == user_id, Transaction.import_id == job.id
    )
    removed = len(db.execute(added.returning(Transaction.id)).all())
    db.delete(job)
    audit.record(db, user_id, "import.undone", "import_job", job.id, {"removed": removed})
    db.commit()
