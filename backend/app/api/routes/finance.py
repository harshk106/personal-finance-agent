"""Accounts, categories, statement upload, transactions and totals. All require sign-in."""

import uuid
from datetime import date
from pathlib import PurePosixPath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import AfterValidator

from app.api.dependencies import CurrentUser, DbSession
from app.models import Transaction
from app.schemas.finance import (
    AccountCreate,
    AccountResponse,
    BalanceUpdate,
    CategorisedResponse,
    CategoryCreate,
    CategoryResponse,
    CategoryTotalResponse,
    ExpenseCreate,
    FlowResponse,
    ImportResponse,
    MatchResponse,
    MatchSide,
    MergeRequest,
    MonthResponse,
    PayeeRuleResponse,
    ProfileResponse,
    SalaryUpdate,
    SummaryResponse,
    TransactionPage,
    TransactionResponse,
    TransactionUpdate,
    UpcomingResponse,
)
from app.schemas.text import ensure_storable
from app.services import (
    accounts,
    analytics,
    categories,
    expenses,
    imports,
    payees,
    profile,
    transactions,
)
from app.services.filters import View

router = APIRouter()

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
Month = Annotated[str | None, Query(pattern=r"^(19|20)\d{2}-(0[1-9]|1[0-2])$")]
FinancialYear = Annotated[int | None, Query(ge=1900, le=2099)]


def _period(month: Month = None, fy: FinancialYear = None) -> tuple[str | None, int | None]:
    """A month, a financial year (April to March, by starting year) or, with neither, all time."""
    if month and fy:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a month or a year")
    return month, fy


Period = Annotated[tuple[str | None, int | None], Depends(_period)]
Search = Annotated[str | None, Query(max_length=100), AfterValidator(ensure_storable)]


@router.get("/accounts", response_model=list[AccountResponse], tags=["accounts"])
def list_accounts(me: CurrentUser, db: DbSession):
    return accounts.list_accounts(db, me.user.id)


@router.post("/accounts", response_model=AccountResponse, status_code=201, tags=["accounts"])
def create_account(body: AccountCreate, me: CurrentUser, db: DbSession):
    return accounts.create_account(
        db,
        me.user.id,
        body.account_name,
        body.account_type,
        body.institution_name,
        body.account_number_last4,
    )


@router.get("/categories", response_model=list[CategoryResponse], tags=["categories"])
def list_categories(me: CurrentUser, db: DbSession):
    return categories.list_categories(db, me.user.id)


@router.post("/categories", response_model=CategoryResponse, status_code=201, tags=["categories"])
def create_category(body: CategoryCreate, me: CurrentUser, db: DbSession):
    return categories.create_category(db, me.user.id, body.name, body.category_type)


@router.post("/imports", response_model=ImportResponse, status_code=201, tags=["imports"])
def upload_statement(
    me: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    account_id: Annotated[uuid.UUID | None, Form()] = None,
    source: Annotated[accounts.Source | None, Form()] = None,
):
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is larger than 5 MB")
    name = PurePosixPath((file.filename or "statement").replace("\\", "/")).name
    name = "".join(char for char in name if char.isprintable())[-200:]
    return imports.import_statement(db, me.user.id, name, content, account_id, source)


@router.get("/imports", response_model=list[ImportResponse], tags=["imports"])
def list_imports(me: CurrentUser, db: DbSession):
    return imports.list_imports(db, me.user.id)


@router.delete("/imports/{import_id}", status_code=204, tags=["imports"])
def undo_import(import_id: uuid.UUID, me: CurrentUser, db: DbSession) -> None:
    imports.undo_import(db, me.user.id, import_id)


def _transaction(row: Transaction, category_name: str | None, card: bool) -> TransactionResponse:
    fields = TransactionResponse.model_fields.keys() - {"category_name", "on_card"}
    values = {name: getattr(row, name) for name in fields}
    return TransactionResponse(**values, category_name=category_name, on_card=card)


@router.get("/transactions", response_model=TransactionPage, tags=["transactions"])
def list_transactions(
    me: CurrentUser,
    db: DbSession,
    period: Period,
    view: View = "all",
    direction: Literal["CREDIT", "DEBIT"] | None = None,
    category: uuid.UUID | Literal["none"] | None = None,
    q: Search = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    wanted = transactions.Listing(
        *period, view=view, direction=direction, category=category, search=q
    )
    rows, total = transactions.list_transactions(db, me.user.id, wanted, limit, offset)
    return TransactionPage(items=[_transaction(*row) for row in rows], total=total)


# POST, not PATCH: some browser setups passed the permission check and then never sent a PATCH.
@router.post(
    "/transactions/{transaction_id}/category",
    response_model=CategorisedResponse,
    tags=["transactions"],
)
def set_category(
    transaction_id: uuid.UUID, body: TransactionUpdate, me: CurrentUser, db: DbSession
):
    done = transactions.set_category(
        db, me.user.id, transaction_id, body.category_id, body.remember
    )
    return CategorisedResponse(
        transaction=_transaction(*done.row), payee=done.payee, also_updated=done.also_updated
    )


@router.post("/expenses", response_model=TransactionResponse, status_code=201, tags=["expenses"])
def add_expense(body: ExpenseCreate, me: CurrentUser, db: DbSession):
    done = expenses.add_expense(
        db,
        me.user.id,
        amount=body.amount,
        what=body.what,
        spent_on=body.spent_on,
        category_id=body.category_id,
        paid_with=body.paid_with,
        from_withdrawn_cash=body.from_withdrawn_cash,
    )
    return _transaction(*done)


@router.delete("/expenses/{expense_id}", status_code=204, tags=["expenses"])
def delete_expense(expense_id: uuid.UUID, me: CurrentUser, db: DbSession) -> None:
    expenses.delete_expense(db, me.user.id, expense_id)


@router.get("/expenses/matches", response_model=list[MatchResponse], tags=["expenses"])
def expense_matches(me: CurrentUser, db: DbSession):
    def side(row: Transaction, category: str | None) -> MatchSide:
        return MatchSide(
            id=row.id,
            transaction_date=row.transaction_date,
            amount=row.amount,
            raw_description=row.raw_description,
            category_name=category,
        )

    return [
        MatchResponse(
            expense=side(m.expense, m.expense_category),
            statement=side(m.statement, m.statement_category),
        )
        for m in expenses.find_matches(db, me.user.id)
    ]


@router.post("/expenses/{expense_id}/merge", status_code=204, tags=["expenses"])
def merge_expense(
    expense_id: uuid.UUID, body: MergeRequest, me: CurrentUser, db: DbSession
) -> None:
    expenses.merge(db, me.user.id, expense_id, body.statement_id)


@router.post("/expenses/{expense_id}/not-matched", status_code=204, tags=["expenses"])
def expense_not_matched(expense_id: uuid.UUID, me: CurrentUser, db: DbSession) -> None:
    expenses.dismiss(db, me.user.id, expense_id)


@router.get("/payees", response_model=list[PayeeRuleResponse], tags=["payees"])
def list_payees(me: CurrentUser, db: DbSession):
    return payees.list_rules(db, me.user.id)


@router.post("/payees/{rule_id}/forget", status_code=204, tags=["payees"])
def forget_payee(rule_id: uuid.UUID, me: CurrentUser, db: DbSession) -> None:
    payees.forget(db, me.user.id, rule_id)


@router.get("/profile", response_model=ProfileResponse, tags=["profile"])
def get_profile(me: CurrentUser, db: DbSession):
    return profile.get_profile(db, me.user.id)


@router.post("/profile/salary", response_model=ProfileResponse, tags=["profile"])
def set_salary(body: SalaryUpdate, me: CurrentUser, db: DbSession):
    return profile.set_salary(db, me.user.id, body.model_dump(exclude_unset=True))


@router.post("/profile/balance", response_model=ProfileResponse, tags=["profile"])
def set_balance(body: BalanceUpdate, me: CurrentUser, db: DbSession):
    return profile.set_balance(db, me.user.id, body.bank_balance)


@router.get("/analytics/months", response_model=list[MonthResponse], tags=["analytics"])
def monthly_totals(me: CurrentUser, db: DbSession):
    return analytics.monthly_totals(db, me.user.id)


@router.get("/analytics/upcoming", response_model=UpcomingResponse, tags=["analytics"])
def upcoming_salary(me: CurrentUser, db: DbSession):
    return analytics.upcoming_salary(db, me.user.id, date.today())


@router.get("/analytics/summary", response_model=SummaryResponse, tags=["analytics"])
def summary(me: CurrentUser, db: DbSession, period: Period):
    return analytics.summary(db, me.user.id, *period)


@router.get("/analytics/flow", response_model=FlowResponse, tags=["analytics"])
def money_flow(me: CurrentUser, db: DbSession, period: Period):
    return analytics.flow(db, me.user.id, *period)


@router.get("/analytics/categories", response_model=list[CategoryTotalResponse], tags=["analytics"])
def category_totals(me: CurrentUser, db: DbSession, period: Period):
    return analytics.category_totals(db, me.user.id, *period)
