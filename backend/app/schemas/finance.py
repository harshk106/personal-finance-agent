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
    on_card: bool
    manual: bool
    paid_from_cash: bool


class TransactionPage(BaseModel):
    items: list[TransactionResponse]
    total: int


class TransactionUpdate(BaseModel):
    category_id: uuid.UUID | None
    remember: bool = True


class CategorisedResponse(BaseModel):
    transaction: TransactionResponse
    payee: str | None
    also_updated: int


class PayeeRuleResponse(BaseModel):
    id: uuid.UUID
    payee: str
    direction: str
    category_name: str


Money = Annotated[Decimal, Field(max_digits=18, decimal_places=2)]


class SalaryUpdate(BaseModel):
    monthly_salary: Annotated[Money, Field(gt=0)] | None
    same_until: Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")] | None = None
    pays_next_month: bool | None = None


class BalanceUpdate(BaseModel):
    bank_balance: Money | None


class ProfileResponse(_FromModel):
    monthly_salary: Decimal | None
    bank_balance: Decimal | None
    bank_balance_on: date | None
    bank_balance_from: str | None
    salary_next_month: bool
    salary_until: str | None


class MonthResponse(_FromModel):
    month: str
    income: Decimal
    expense: Decimal
    savings: Decimal
    invested: Decimal
    salary: Decimal | None
    salary_source: Literal["statement", "entered", "mixed"] | None
    salary_paid_on: date | None
    left: Decimal | None


class UpcomingResponse(_FromModel):
    months: list[str]
    salary: Decimal | None
    total: Decimal | None


class SummaryResponse(_FromModel):
    income: Decimal
    expense: Decimal
    savings: Decimal
    invested: Decimal
    card_expense: Decimal
    other_expense: Decimal
    card_bills_paid: Decimal
    cash_logged: Decimal
    months_with_data: int
    counts: dict[str, int]
    salary_received: Decimal
    other_income: Decimal
    monthly_salary: Decimal | None
    salary: Decimal | None
    salary_source: Literal["statement", "entered", "mixed"] | None
    salary_paid_on: date | None
    months_without_salary: int
    saved: Decimal | None
    left: Decimal | None
    spent_share: int | None
    invested_share: int | None
    left_share: int | None


class CategoryTotalResponse(_FromModel):
    category_id: uuid.UUID | None
    name: str
    amount: Decimal
    share: int | None


PaidWith = Literal["BANK", "CARD", "CASH"]


class ExpenseCreate(BaseModel):
    amount: Annotated[Money, Field(gt=0)]
    what: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
        AfterValidator(ensure_storable),
    ]
    spent_on: date
    category_id: uuid.UUID | None = None
    paid_with: PaidWith = "BANK"
    # For cash: whether it came from money withdrawn at an ATM, so it is not counted twice.
    from_withdrawn_cash: bool = True


class MatchSide(BaseModel):
    id: uuid.UUID
    transaction_date: date
    amount: Decimal
    raw_description: str
    category_name: str | None


class MatchResponse(BaseModel):
    expense: MatchSide
    statement: MatchSide


class MergeRequest(BaseModel):
    statement_id: uuid.UUID


class ChatRequest(BaseModel):
    message: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=1000),
        AfterValidator(ensure_storable),
    ]


class ChatMessageResponse(_FromModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    sources: list[dict[str, Any]] | None
    unverified: list[str] | None
    created_at: datetime


class SortGroup(BaseModel):
    key: str
    direction: str
    count: int
    total: Decimal
    transaction_ids: list[uuid.UUID]
    samples: list[str]


class SortGroups(BaseModel):
    total_groups: int
    total_transactions: int
    groups: list[SortGroup]


class SortApply(BaseModel):
    transaction_ids: list[uuid.UUID] = Field(min_length=1, max_length=200)
    category_id: uuid.UUID


class SortApplied(BaseModel):
    sorted: int


class SortSuggestion(BaseModel):
    key: str
    category_id: uuid.UUID
    category: str


class FlowPartResponse(_FromModel):
    kind: Literal["spending", "invested", "left", "overspent"]
    name: str
    amount: Decimal
    share: int | None
    category_id: uuid.UUID | None


class FlowResponse(_FromModel):
    salary: Decimal | None
    parts: list[FlowPartResponse]
