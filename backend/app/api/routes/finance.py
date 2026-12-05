"""Accounts, categories, statement upload, transactions and totals. All require sign-in."""

import uuid
from pathlib import PurePosixPath
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile, status

from app.api.dependencies import CurrentUser, DbSession
from app.models import Transaction
from app.schemas.finance import (
    AccountCreate,
    AccountResponse,
    CategoryCreate,
    CategoryResponse,
    CategoryTotalResponse,
    ImportResponse,
    MonthResponse,
    TransactionPage,
    TransactionResponse,
    TransactionUpdate,
)
from app.services import accounts, analytics, categories, imports, transactions

router = APIRouter()

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
Month = Annotated[str, Query(pattern=r"^(19|20)\d{2}-(0[1-9]|1[0-2])$")]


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
    account_id: Annotated[uuid.UUID, Form()],
    file: Annotated[UploadFile, File()],
):
    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is larger than 5 MB")
    name = PurePosixPath((file.filename or "statement").replace("\\", "/")).name
    name = "".join(char for char in name if char.isprintable())[-200:]
    return imports.import_statement(db, me.user.id, account_id, name, content)


@router.get("/imports", response_model=list[ImportResponse], tags=["imports"])
def list_imports(me: CurrentUser, db: DbSession):
    return imports.list_imports(db, me.user.id)


@router.delete("/imports/{import_id}", status_code=204, tags=["imports"])
def undo_import(import_id: uuid.UUID, me: CurrentUser, db: DbSession) -> None:
    imports.undo_import(db, me.user.id, import_id)


def _transaction(row: Transaction, category_name: str | None) -> TransactionResponse:
    fields = TransactionResponse.model_fields.keys() - {"category_name"}
    values = {name: getattr(row, name) for name in fields}
    return TransactionResponse(**values, category_name=category_name)


@router.get("/transactions", response_model=TransactionPage, tags=["transactions"])
def list_transactions(
    me: CurrentUser,
    db: DbSession,
    month: Month | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
):
    rows, total = transactions.list_transactions(db, me.user.id, month, limit, offset)
    return TransactionPage(items=[_transaction(*row) for row in rows], total=total)


@router.patch(
    "/transactions/{transaction_id}", response_model=TransactionResponse, tags=["transactions"]
)
def update_transaction(
    transaction_id: uuid.UUID, body: TransactionUpdate, me: CurrentUser, db: DbSession
):
    return _transaction(
        *transactions.set_category(db, me.user.id, transaction_id, body.category_id)
    )


@router.get("/analytics/months", response_model=list[MonthResponse], tags=["analytics"])
def monthly_totals(me: CurrentUser, db: DbSession):
    return analytics.monthly_totals(db, me.user.id)


@router.get("/analytics/categories", response_model=list[CategoryTotalResponse], tags=["analytics"])
def category_totals(month: Month, me: CurrentUser, db: DbSession):
    return analytics.category_totals(db, me.user.id, month)
