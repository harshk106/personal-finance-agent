"""Request and response models. Money is serialised as a string, so no precision is lost."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.text import ensure_storable

Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
    AfterValidator(ensure_storable),
]
AccountType = Literal["SAVINGS", "CURRENT", "CREDIT_CARD", "WALLET", "CASH"]
CategoryType = Literal["EXPENSE", "INCOME", "TRANSFER"]


class _FromModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class AccountCreate(BaseModel):
    account_name: Name
    account_type: AccountType
    institution_name: Name | None = None
    account_number_last4: str | None = Field(default=None, pattern=r"^[0-9]{4}$")


class AccountResponse(_FromModel):
    id: uuid.UUID
    account_name: str
    account_type: str
    institution_name: str | None
    account_number_last4: str | None
    currency: str


class CategoryCreate(BaseModel):
    name: Name
    category_type: CategoryType


class CategoryResponse(_FromModel):
    id: uuid.UUID
    name: str
    category_type: str
    user_id: uuid.UUID | None


class ImportResponse(_FromModel):
    id: uuid.UUID
    account_id: uuid.UUID
    file_name: str
    status: str
    total_rows: int
    successful_rows: int
    duplicate_rows: int
    failed_rows: int
    error_report: dict[str, Any] | None
    created_at: datetime


class TransactionResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    transaction_date: date
    amount: Decimal
    direction: str
    transaction_type: str
    raw_description: str
    category_id: uuid.UUID | None
    category_name: str | None


class TransactionPage(BaseModel):
    items: list[TransactionResponse]
    total: int


class TransactionUpdate(BaseModel):
    category_id: uuid.UUID | None


class MonthResponse(_FromModel):
    month: str
    income: Decimal
    expense: Decimal
    savings: Decimal


class CategoryTotalResponse(_FromModel):
    category_id: uuid.UUID | None
    name: str
    amount: Decimal
