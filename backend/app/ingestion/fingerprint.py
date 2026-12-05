"""Deterministic identity for a statement row, so re-uploads never double count."""

import hashlib
import json
import uuid
from collections import Counter

from app.ingestion.parser import ParsedRow


def normalise_text(value: str) -> str:
    return " ".join(value.split()).upper()


def fingerprints(account_id: uuid.UUID, rows: list[ParsedRow]) -> list[str]:
    """One fingerprint per row. Identical rows in a statement are numbered, so both survive."""
    seen: Counter[tuple[str, ...]] = Counter()
    result = []
    for row in rows:
        key = (
            str(account_id),
            row.transaction_date.isoformat(),
            str(row.amount),
            row.direction,
            normalise_text(row.raw_description),
            normalise_text(row.reference or ""),
        )
        payload = json.dumps([*key, seen[key]])
        seen[key] += 1
        result.append(hashlib.sha256(payload.encode()).hexdigest())
    return result
