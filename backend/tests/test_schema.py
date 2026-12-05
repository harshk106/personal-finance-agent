"""The initial schema: isolation between users, integrity rules and migration hygiene."""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pytest
from alembic.config import Config
from sqlalchemy import Engine, delete, func, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from alembic import command
from app.db.session import set_current_user
from app.models import AuditEvent, Category, FinancialAccount, ImportJob, Transaction, User


@dataclass
class Seed:
    user_id: uuid.UUID
    account_id: uuid.UUID
    import_id: uuid.UUID
    category_id: uuid.UUID
    transaction_id: uuid.UUID


def _transaction(seed: Seed, **overrides: object) -> Transaction:
    values: dict[str, object] = {
        "user_id": seed.user_id,
        "account_id": seed.account_id,
        "transaction_date": date(2026, 11, 5),
        "amount": Decimal("50.00"),
        "currency": "INR",
        "direction": "DEBIT",
        "transaction_type": "EXPENSE",
        "raw_description": "UPI/TEA STALL",
        "fingerprint": uuid.uuid4().hex * 2,
    }
    return Transaction(**(values | overrides))


def _seed(engine: Engine) -> Seed:
    """Create one user and their data through the application role. Both users look alike."""
    user_id = uuid.uuid4()
    with Session(engine, expire_on_commit=False) as session:
        set_current_user(session, user_id)
        session.add(User(id=user_id, email=f"{user_id.hex}@example.test"))
        session.flush()
        account = FinancialAccount(user_id=user_id, account_name="Main", account_type="SAVINGS")
        category = Category(user_id=user_id, name="Food", category_type="EXPENSE")
        session.add_all([account, category])
        session.flush()
        job = ImportJob(
            user_id=user_id,
            account_id=account.id,
            file_name="synthetic.csv",
            file_type="CSV",
            file_sha256="0" * 64,
        )
        session.add(job)
        session.flush()
        seed = Seed(user_id, account.id, job.id, category.id, uuid.uuid4())
        session.add(
            _transaction(seed, id=seed.transaction_id, import_id=job.id, category_id=category.id)
        )
        session.add(AuditEvent(user_id=user_id, actor="USER", action="seed"))
        session.commit()
    return seed


@pytest.fixture
def users(app_engine: Engine, owner_engine: Engine) -> Iterator[tuple[Seed, Seed]]:
    yield _seed(app_engine), _seed(app_engine)
    with owner_engine.begin() as connection:
        connection.execute(text("DELETE FROM users"))
        connection.execute(text("DELETE FROM categories WHERE name = 'Test default'"))


@pytest.fixture
def as_a(app_engine: Engine, users: tuple[Seed, Seed]) -> Iterator[Session]:
    with Session(app_engine) as session:
        set_current_user(session, users[0].user_id)
        yield session


ALL_MODELS = [User, FinancialAccount, Category, ImportJob, Transaction, AuditEvent]


def _count_owned(model: type):
    """Count rows that belong to someone, leaving out the default categories."""
    owner = model.id if model is User else model.user_id
    return select(func.count()).select_from(model).where(owner.is_not(None))


@pytest.mark.parametrize("model", ALL_MODELS)
def test_user_sees_only_their_own_rows(as_a: Session, model: type) -> None:
    assert as_a.scalar(_count_owned(model)) == 1


@pytest.mark.parametrize("model", ALL_MODELS)
def test_nothing_is_visible_without_a_user(
    app_engine: Engine, users: tuple[Seed, Seed], model: type
) -> None:
    with Session(app_engine) as session:
        assert session.scalar(_count_owned(model)) == 0


def test_user_context_survives_commit_and_does_not_leak(
    app_engine: Engine, as_a: Session, users: tuple[Seed, Seed]
) -> None:
    as_a.commit()
    assert as_a.scalar(select(Transaction.id)) == users[0].transaction_id
    as_a.close()

    with Session(app_engine) as session:  # reuses the pooled connection
        assert session.scalars(select(Transaction.id)).all() == []


def test_cannot_change_or_delete_another_users_rows(
    as_a: Session, users: tuple[Seed, Seed]
) -> None:
    theirs = Transaction.id == users[1].transaction_id
    assert as_a.execute(update(Transaction).where(theirs).values(merchant="x")).rowcount == 0
    assert as_a.execute(delete(Transaction).where(theirs)).rowcount == 0


def test_cannot_insert_rows_for_another_user(as_a: Session, users: tuple[Seed, Seed]) -> None:
    as_a.add(_transaction(users[1]))
    with pytest.raises(ProgrammingError, match="row-level security"):
        as_a.flush()


@pytest.mark.parametrize("reference", ["account_id", "import_id", "category_id"])
def test_cannot_reference_another_users_records(
    as_a: Session, users: tuple[Seed, Seed], reference: str
) -> None:
    a, b = users
    as_a.add(_transaction(a, **{reference: getattr(b, reference)}))
    with pytest.raises(IntegrityError):
        as_a.flush()


def test_cannot_nest_under_another_users_category(as_a: Session, users: tuple[Seed, Seed]) -> None:
    a, b = users
    as_a.add(
        Category(user_id=a.user_id, name="Tea", category_type="EXPENSE", parent_id=b.category_id)
    )
    with pytest.raises(IntegrityError):
        as_a.flush()


def test_system_categories_are_usable_but_read_only(
    owner_engine: Engine, as_a: Session, users: tuple[Seed, Seed]
) -> None:
    with Session(owner_engine, expire_on_commit=False) as owner:
        system = Category(name="Test default", category_type="EXPENSE")
        owner.add(system)
        owner.commit()

    as_a.add(_transaction(users[0], category_id=system.id))
    as_a.flush()
    target = Category.id == system.id
    assert as_a.execute(update(Category).where(target).values(name="x")).rowcount == 0
    assert as_a.execute(delete(Category).where(target)).rowcount == 0
    as_a.add(Category(name="Fake default", category_type="EXPENSE"))
    with pytest.raises(ProgrammingError, match="row-level security"):
        as_a.flush()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE users SET role = 'ADMIN'",
        "UPDATE audit_events SET action = 'x'",
        "DELETE FROM audit_events",
        "TRUNCATE transactions",
        "ALTER TABLE transactions DISABLE ROW LEVEL SECURITY",
        "SELECT * FROM alembic_version",
    ],
)
def test_application_role_is_restricted(as_a: Session, statement: str) -> None:
    with pytest.raises(ProgrammingError, match="permission denied|must be owner"):
        as_a.execute(text(statement))


@pytest.mark.parametrize(
    "overrides",
    [{"amount": Decimal("-1.00")}, {"direction": "SIDEWAYS"}, {"transaction_type": "GIFT"}],
)
def test_invalid_transactions_are_rejected(
    as_a: Session, users: tuple[Seed, Seed], overrides: dict[str, object]
) -> None:
    as_a.add(_transaction(users[0], **overrides))
    with pytest.raises(DBAPIError):
        as_a.flush()


def test_money_keeps_exact_paise(as_a: Session, users: tuple[Seed, Seed]) -> None:
    amount = Decimal("1234567890123456.78")
    row = _transaction(users[0], amount=amount)
    as_a.add(row)
    as_a.flush()
    assert as_a.scalar(select(Transaction.amount).where(Transaction.id == row.id)) == amount


def test_same_fingerprint_cannot_be_imported_twice(as_a: Session, users: tuple[Seed, Seed]) -> None:
    as_a.add_all([_transaction(users[0], fingerprint="f" * 64) for _ in range(2)])
    with pytest.raises(IntegrityError):
        as_a.flush()


def test_deleting_an_account_removes_only_that_users_data(
    owner_engine: Engine, as_a: Session, users: tuple[Seed, Seed]
) -> None:
    as_a.execute(delete(User).where(User.id == users[0].user_id))
    as_a.commit()
    with Session(owner_engine) as owner:
        for model in ALL_MODELS:
            assert owner.scalar(_count_owned(model)) == 1


def test_every_table_forces_row_level_security(owner_engine: Engine) -> None:
    query = text(
        "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace "
        "AND relkind = 'r' AND relname <> 'alembic_version' "
        "AND NOT (relrowsecurity AND relforcerowsecurity)"
    )
    with owner_engine.connect() as connection:
        assert connection.execute(query).scalars().all() == []


def test_models_match_migrations(alembic_config: Config) -> None:
    command.check(alembic_config)


def test_migration_can_be_reversed(alembic_config: Config, app_engine: Engine) -> None:
    app_engine.dispose()
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
