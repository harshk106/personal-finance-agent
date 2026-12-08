"""Upload to totals, end to end. Expected figures are added up by hand from the sample file."""

from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
import xlwt
from fastapi.testclient import TestClient

from app.api.routes.finance import MAX_UPLOAD_BYTES
from app.main import app
from app.services.payees import payee_key

SAMPLE = (Path(__file__).resolve().parents[2] / "frontend/public/sample-statement.csv").read_bytes()


def _sign_up(client: TestClient, email: str) -> TestClient:
    body = {"email": email, "password": "synthetic-pass-123"}
    assert client.post("/auth/register", json=body).status_code == 201
    return client


def _account(client: TestClient, **extra: str) -> str:
    body = {"account_name": "Main", "account_type": "SAVINGS"} | extra
    response = client.post("/accounts", json=body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _upload(client: TestClient, account_id: str, content: bytes = SAMPLE, name: str = "s.csv"):
    return client.post("/imports", data={"account_id": account_id}, files={"file": (name, content)})


def _category(client: TestClient, name: str) -> str:
    return next(c["id"] for c in client.get("/categories").json() if c["name"] == name)


def _find(client: TestClient, text: str) -> dict:
    items = client.get("/transactions", params={"limit": 200}).json()["items"]
    return next(t for t in items if text in t["raw_description"])


@pytest.fixture
def me(client: TestClient) -> TestClient:
    return _sign_up(client, "asha@example.com")


@pytest.fixture
def loaded(me: TestClient) -> TestClient:
    assert _upload(me, _account(me)).status_code == 201
    return me


def test_upload_imports_every_row_once(me: TestClient) -> None:
    account = _account(me)

    first = _upload(me, account).json()
    again = _upload(me, account).json()

    assert (first["successful_rows"], first["duplicate_rows"], first["failed_rows"]) == (18, 0, 0)
    assert (again["successful_rows"], again["duplicate_rows"]) == (0, 18)
    assert me.get("/transactions").json()["total"] == 18


def test_overlapping_statement_adds_only_new_rows(me: TestClient) -> None:
    account = _account(me)
    _upload(me, account)
    extra = SAMPLE + b"29/11/2026,NEW CAFE,U1200,100.00,\n"

    result = _upload(me, account, extra).json()

    assert (result["successful_rows"], result["duplicate_rows"]) == (1, 18)


def test_monthly_totals_are_exact(loaded: TestClient) -> None:
    # Nov spend: 20000 + 780.25 + 50 + 50 + 4999 - 999 refund + 1450 + 3000 + 17.70.
    # The 10000 self transfer is neither spending nor income.
    assert loaded.get("/analytics/months").json() == [
        {
            "month": "2026-10",
            "income": "80000.00",
            "expense": "23719.50",
            "savings": "56280.50",
            "invested": "0.00",
            "salary": "80000.00",
            "salary_source": "statement",
            "salary_paid_on": "2026-10-01",
            "left": "56280.50",
        },
        {
            "month": "2026-11",
            "income": "80212.00",
            "expense": "29347.95",
            "savings": "50864.05",
            "invested": "0.00",
            "salary": "80000.00",
            "salary_source": "statement",
            "salary_paid_on": "2026-11-01",
            "left": "50652.05",
        },
    ]


def test_category_totals_are_exact_and_add_up(loaded: TestClient) -> None:
    rows = loaded.get("/analytics/categories", params={"month": "2026-11"}).json()

    assert {row["name"]: row["amount"] for row in rows} == {
        "Rent": "20000.00",
        "Shopping": "4000.00",
        "Cash Withdrawal": "3000.00",
        "Bills & Utilities": "1450.00",
        "Food & Dining": "880.25",
        "Fees & Charges": "17.70",
    }
    assert [row["name"] for row in rows][:2] == ["Rent", "Shopping"]


def test_changing_a_category_changes_the_totals(loaded: TestClient) -> None:
    atm = _find(loaded, "ATM")
    transfer = _category(loaded, "Own Account Transfer")

    changed = loaded.post(f"/transactions/{atm['id']}/category", json={"category_id": transfer})

    assert changed.json()["transaction"]["transaction_type"] == "TRANSFER"
    assert loaded.get("/analytics/months").json()[1]["expense"] == "26347.95"


def test_money_out_cannot_be_income(loaded: TestClient) -> None:
    salary = _category(loaded, "Salary")

    response = loaded.post(f"/transactions/{_find(loaded, 'ATM')['id']}/category",
                           json={"category_id": salary})  # fmt: skip

    assert response.status_code == 422


def test_custom_categories(loaded: TestClient) -> None:
    body = {"name": "Chai", "category_type": "EXPENSE"}
    created = loaded.post("/categories", json=body)
    assert created.status_code == 201
    assert loaded.post("/categories", json=body | {"name": "chai"}).status_code == 409
    assert loaded.post("/categories", json=body | {"name": "rent"}).status_code == 409

    tea = _find(loaded, "TEA")
    loaded.post(f"/transactions/{tea['id']}/category", json={"category_id": created.json()["id"]})

    rows = loaded.get("/analytics/categories", params={"month": "2026-11"}).json()
    # Both tea stall payments follow the choice.
    assert {"Chai": "100.00"}.items() <= {r["name"]: r["amount"] for r in rows}.items()


def test_another_user_can_reach_nothing(loaded: TestClient) -> None:
    mine = _find(loaded, "ATM")
    private = loaded.post("/categories", json={"name": "Secret", "category_type": "EXPENSE"}).json()
    my_account = loaded.get("/accounts").json()[0]["id"]
    other = _sign_up(TestClient(app), "ravi@example.com")

    assert other.get("/accounts").json() == []
    assert other.get("/transactions").json()["total"] == 0
    assert other.get("/imports").json() == []
    assert other.get("/analytics/months").json() == []
    assert "Secret" not in [c["name"] for c in other.get("/categories").json()]
    assert _upload(other, my_account).status_code == 404
    patch = other.post(f"/transactions/{mine['id']}/category", json={"category_id": None})
    assert patch.status_code == 404

    other_account = _account(other)
    _upload(other, other_account)
    theirs = _find(other, "ATM")
    steal = other.post(
        f"/transactions/{theirs['id']}/category", json={"category_id": private["id"]}
    )
    assert steal.status_code == 404


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/accounts"),
        ("get", "/categories"),
        ("get", "/imports"),
        ("get", "/transactions"),
        ("get", "/analytics/months"),
        ("get", "/analytics/categories?month=2026-11"),
        ("post", "/imports"),
    ],
)
def test_everything_requires_sign_in(client: TestClient, method: str, path: str) -> None:
    assert getattr(client, method)(path).status_code in (401, 422)
    if method == "get":
        assert client.get(path).status_code == 401


def test_bad_uploads_leave_nothing_behind(me: TestClient) -> None:
    account = _account(me)

    assert _upload(me, account, b"nonsense", "s.csv").status_code == 422
    assert _upload(me, account, SAMPLE, "s.pdf").status_code == 422
    assert _upload(me, account, b"x" * (MAX_UPLOAD_BYTES + 1)).status_code == 413
    assert me.get("/imports").json() == []


def test_row_errors_are_reported_without_contents(me: TestClient) -> None:
    content = b"Date,Narration,Debit,Credit\nbad-date,PRIVATE PAYEE,10,\n05/11/2026,OK,5,\n"

    result = _upload(me, _account(me), content).json()

    assert (result["successful_rows"], result["failed_rows"]) == (1, 1)
    assert result["error_report"]["rows"][0]["row"] == 2
    assert "PRIVATE" not in str(result["error_report"])


@pytest.mark.parametrize(
    "extra",
    [{"account_type": "GOLD"}, {"account_number_last4": "123456789012"}, {"account_name": "  "}],
)
def test_invalid_accounts_are_rejected(me: TestClient, extra: dict[str, str]) -> None:
    body = {"account_name": "Main", "account_type": "SAVINGS"} | extra
    assert me.post("/accounts", json=body).status_code == 422


@pytest.mark.parametrize("month", ["2026-13", "nov", "0000-01"])
def test_invalid_month_is_rejected(me: TestClient, month: str) -> None:
    assert me.get("/analytics/categories", params={"month": month}).status_code == 422


def test_undoing_an_upload_removes_only_its_rows(me: TestClient) -> None:
    account = _account(me)
    first = _upload(me, account).json()
    extra = SAMPLE + b"29/11/2026,NEW CAFE,U1200,100.00,\n"
    second = _upload(me, account, extra).json()

    assert me.delete(f"/imports/{second['id']}").status_code == 204

    assert me.get("/transactions").json()["total"] == 18
    assert [job["id"] for job in me.get("/imports").json()] == [first["id"]]
    assert me.get("/analytics/months").json()[1]["expense"] == "29347.95"


def test_an_undone_statement_can_be_uploaded_again(me: TestClient) -> None:
    account = _account(me)
    job = _upload(me, account).json()

    me.delete(f"/imports/{job['id']}")

    assert me.get("/analytics/months").json() == []
    assert me.delete(f"/imports/{job['id']}").status_code == 404
    assert _upload(me, account).json()["successful_rows"] == 18


def test_another_user_cannot_undo_an_upload(me: TestClient) -> None:
    job = _upload(me, _account(me)).json()

    with TestClient(app) as other:
        _sign_up(other, "ravi@example.com")
        assert other.delete(f"/imports/{job['id']}").status_code == 404

    assert (
        me.post(
            "/auth/login", json={"email": "asha@example.com", "password": "synthetic-pass-123"}
        ).status_code
        == 200
    )
    assert me.get("/transactions").json()["total"] == 18


BANK = (
    b"Date,Narration,Withdrawal Amt,Deposit Amt\n"
    b"31/03/2026,SALARY SYNTHETIC,,1000.00\n"
    b"01/04/2026,SALARY SYNTHETIC,,5000.00\n"
    b"05/04/2026,SIP SAMPLE FUND,1200.00,\n"
    b"06/04/2026,CREDIT CARD PAYMENT,700.00,\n"
    b"07/04/2026,BIGBASKET GROCERIES,300.00,\n"
    b"31/03/2027,SIP SAMPLE FUND,800.00,\n"
    b"01/04/2027,SALARY SYNTHETIC,,9000.00\n"
)
CARD = (
    b"Date,Description,Amount,Dr/Cr\n"
    b"10/04/2026,AMAZON PURCHASE,450.00,Dr\n"
    b"11/04/2026,PAYMENT RECEIVED,700.00,Cr\n"
)


def _send(client: TestClient, content: bytes, source: str):
    return client.post("/imports", data={"source": source}, files={"file": ("s.csv", content)})


@pytest.fixture
def two_sources(me: TestClient) -> TestClient:
    assert _send(me, BANK, "BANK").status_code == 201
    assert _send(me, CARD, "CREDIT_CARD").status_code == 201
    return me


def test_upload_by_source_creates_one_account_of_each_kind(two_sources: TestClient) -> None:
    again = _send(two_sources, BANK, "BANK").json()

    assert (again["successful_rows"], again["duplicate_rows"]) == (0, 7)
    kinds = [a["account_type"] for a in two_sources.get("/accounts").json()]
    assert kinds == ["SAVINGS", "CREDIT_CARD"]


def test_bank_upload_reuses_an_existing_account(me: TestClient) -> None:
    account = _account(me)

    assert _send(me, BANK, "BANK").json()["account_id"] == account


def test_a_bad_file_creates_no_account(me: TestClient) -> None:
    assert _send(me, b"nothing useful", "BANK").status_code == 422
    assert me.get("/accounts").json() == []


@pytest.mark.parametrize("data", [{}, {"source": "CASH"}])
def test_upload_must_say_where_it_goes(me: TestClient, data: dict[str, str]) -> None:
    response = me.post("/imports", data=data, files={"file": ("s.csv", BANK)})

    assert response.status_code == 422


def test_financial_year_runs_april_to_march(two_sources: TestClient) -> None:
    # Spend: 300 groceries + 450 on the card. The 700 bill payment is not counted again.
    assert two_sources.get("/analytics/summary", params={"fy": 2026}).json() == {
        "income": "5000.00",
        "expense": "750.00",
        "savings": "4250.00",
        "invested": "2000.00",
        "card_expense": "450.00",
        "other_expense": "300.00",
        "card_bills_paid": "700.00",
        "cash_logged": "0.00",
        "months_with_data": 2,
        "counts": {
            "all": 7,
            "uncategorised": 0,
            "card": 3,
            "investments": 2,
            "income": 1,
            "added": 0,
        },
        "salary_received": "5000.00",
        "other_income": "0.00",
        "monthly_salary": None,
        "salary": "5000.00",
        "salary_source": "statement",
        "salary_paid_on": None,
        "months_without_salary": 1,
        "saved": "4250.00",
        "left": "2250.00",
        "spent_share": 15,
        "invested_share": 40,
        "left_share": 45,
    }
    everything = two_sources.get("/analytics/summary").json()
    assert (everything["income"], everything["months_with_data"]) == ("15000.00", 4)


def test_an_empty_period_is_all_zeroes(me: TestClient) -> None:
    body = me.get("/analytics/summary", params={"month": "2026-01"}).json()

    assert (body["income"], body["salary"], body["counts"]["all"]) == ("0.00", None, 0)


def test_views_search_and_category_filters(two_sources: TestClient) -> None:
    def names(**params) -> list[str]:
        body = two_sources.get("/transactions", params={"fy": 2026} | params).json()
        assert body["total"] == len(body["items"])
        return sorted(t["raw_description"] for t in body["items"])

    assert names(view="card") == ["AMAZON PURCHASE", "CREDIT CARD PAYMENT", "PAYMENT RECEIVED"]
    assert names(view="investments") == ["SIP SAMPLE FUND", "SIP SAMPLE FUND"]
    assert names(q="grocer") == ["BIGBASKET GROCERIES"]
    assert names(q="%") == []
    assert names(category=_category(two_sources, "Shopping")) == ["AMAZON PURCHASE"]
    assert names(category="none") == []
    cards = two_sources.get("/transactions", params={"view": "card"}).json()["items"]
    assert {t["raw_description"]: t["on_card"] for t in cards}["CREDIT CARD PAYMENT"] is False


@pytest.mark.parametrize(
    "params", [{"month": "2026-04", "fy": 2026}, {"fy": 26}, {"view": "x"}, {"q": "a\x00"}]
)
def test_bad_filters_are_rejected(me: TestClient, params: dict) -> None:
    assert me.get("/transactions", params=params).status_code == 422


def test_an_old_excel_statement_can_be_uploaded(me: TestClient) -> None:
    book = xlwt.Workbook()
    sheet = book.add_sheet("Statement")
    for line, cells in enumerate(
        [["Date", "Narration", "Debit", "Credit"], ["05/11/2026", "TEA STALL", 50, ""]]
    ):
        for column, value in enumerate(cells):
            sheet.write(line, column, value)
    buffer = BytesIO()
    book.save(buffer)

    response = _upload(me, _account(me), buffer.getvalue(), "s.xls")

    assert response.status_code == 201, response.text
    assert response.json()["successful_rows"] == 1


PAYEES = (
    b"Date,Narration,Debit,Credit,Closing Balance\n"
    b"05/10/2026,UPI-RAVI SAMPLE-RAVI.S@OKSAMPLE-111111,100.00,,9900.00\n"
    b"06/10/2026,UPI-RAVI SAMPLE-RAVI.S@OKSAMPLE-222222,200.00,,9700.00\n"
    b"07/10/2026,UPI-OTHER SHOP-SHOP9@OKSAMPLE-333333,50.00,,9650.00\n"
    b"08/10/2026,UPI-RAVI SAMPLE-RAVI.S@OKSAMPLE-444444,,500.00,10150.00\n"
)


def _choose(client: TestClient, row: dict, category: str | None, **extra) -> dict:
    body = {"category_id": _category(client, category) if category else None} | extra
    response = client.post(f"/transactions/{row['id']}/category", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _categories_by_reference(client: TestClient) -> dict[str, str | None]:
    items = client.get("/transactions", params={"limit": 200}).json()["items"]
    return {t["raw_description"][-6:]: t["category_name"] for t in items}


@pytest.mark.parametrize(
    ("description", "key"),
    [
        ("UPI-RAVI SAMPLE-RAVI.S@OKSAMPLE-123", "ravi.s@oksample"),
        ("NEFT DR-HDFC0000001-SAMPLE LANDLORD-N123456", "sample landlord"),
        ("UPI/DR/123456/PAYMENT", None),
    ],
)
def test_payee_keys(description: str, key: str | None) -> None:
    assert payee_key(description) == key


def test_a_chosen_category_is_remembered_for_the_payee(me: TestClient) -> None:
    account = _account(me)
    _upload(me, account, PAYEES)

    done = _choose(me, _find(me, "111111"), "Food & Dining")

    assert (done["payee"], done["also_updated"]) == ("ravi.s@oksample", 1)
    # Money received from the same person is left alone.
    assert _categories_by_reference(me) == {
        "111111": "Food & Dining",
        "222222": "Food & Dining",
        "333333": None,
        "444444": None,
    }
    later = (
        b"Date,Narration,Debit,Credit\n09/10/2026,UPI-RAVI SAMPLE-RAVI.S@OKSAMPLE-555555,70.00,\n"
    )
    _upload(me, account, later)
    assert _categories_by_reference(me)["555555"] == "Food & Dining"


def test_hand_set_rows_are_not_overwritten_and_payees_can_be_forgotten(me: TestClient) -> None:
    account = _account(me)
    _upload(me, account, PAYEES)
    _choose(me, _find(me, "222222"), "Rent", remember=False)

    assert _choose(me, _find(me, "111111"), "Travel")["also_updated"] == 0
    assert _categories_by_reference(me)["222222"] == "Rent"
    rule = me.get("/payees").json()[0]
    with TestClient(app) as other:
        _sign_up(other, "ravi@example.com")
        assert other.get("/payees").json() == []
        assert other.post(f"/payees/{rule['id']}/forget").status_code == 404
    me.post("/auth/login", json={"email": "asha@example.com", "password": "synthetic-pass-123"})
    assert me.post(f"/payees/{rule['id']}/forget").status_code == 204
    assert me.get("/payees").json() == []


def test_salary_leads_the_month(loaded: TestClient) -> None:
    saved = loaded.post("/profile/salary", json={"monthly_salary": "80000"})

    assert saved.json()["monthly_salary"] == "80000.00"
    body = loaded.get("/analytics/summary", params={"month": "2026-11"}).json()
    assert (body["salary_received"], body["other_income"]) == ("80000.00", "212.00")
    assert (body["salary"], body["salary_source"]) == ("80000.00", "statement")
    assert body["left"] == "50652.05"
    month = loaded.get("/analytics/months").json()[-1]
    assert (month["salary"], month["left"]) == ("80000.00", "50652.05")


def test_entered_salary_covers_a_month_without_one(two_sources: TestClient) -> None:
    def months() -> dict:
        return {m["month"]: m for m in two_sources.get("/analytics/months").json()}

    bare = [name for name, m in months().items() if m["salary"] is None]
    assert bare

    two_sources.post("/profile/salary", json={"monthly_salary": "40000"})

    assert {months()[name]["salary_source"] for name in bare} == {"entered"}
    everything = two_sources.get("/analytics/summary").json()
    assert everything["salary_source"] == "mixed"
    assert everything["months_without_salary"] == 0


@pytest.mark.parametrize("amount", ["0", "-5", "10.001", "abc"])
def test_a_bad_salary_is_rejected(me: TestClient, amount: str) -> None:
    assert me.post("/profile/salary", json={"monthly_salary": amount}).status_code == 422


def test_balance_comes_from_the_statement_until_you_enter_a_newer_one(me: TestClient) -> None:
    assert me.get("/profile").json()["bank_balance"] is None
    _upload(me, _account(me), PAYEES)

    found = me.get("/profile").json()
    assert (found["bank_balance"], found["bank_balance_on"], found["bank_balance_from"]) == (
        "10150.00",
        "2026-10-08",
        "statement",
    )
    me.post("/profile/balance", json={"bank_balance": "12000.50"})
    # Entered today, so it stands only if today is on or after the statement's last day.
    assert me.get("/profile").json()["bank_balance_from"] in ("you", "statement")


def test_debit_and_credit_filter_combines_with_views(two_sources: TestClient) -> None:
    def names(**params) -> list[str]:
        body = two_sources.get("/transactions", params={"fy": 2026} | params).json()
        return sorted(t["raw_description"] for t in body["items"])

    assert names(direction="CREDIT") == ["PAYMENT RECEIVED", "SALARY SYNTHETIC"]
    assert len(names(direction="DEBIT")) == 5
    assert names(direction="CREDIT", view="card") == ["PAYMENT RECEIVED"]
    assert two_sources.get("/transactions", params={"direction": "BOTH"}).status_code == 422


MONTH_END = b"""Date,Narration,Debit,Credit
30/03/2026,SALARY SYNTHETIC,,1000.00
05/04/2026,BIGBASKET GROCERIES,100.00,
10/04/2026,SALARY ARREARS SYNTHETIC,,50.00
29/04/2026,SALARY SYNTHETIC,,1000.00
06/05/2026,BIGBASKET GROCERIES,200.00,
"""


def test_month_end_salary_counts_for_the_next_month(me: TestClient) -> None:
    _upload(me, _account(me), MONTH_END)

    def months() -> dict:
        rows = me.get("/analytics/months").json()
        return {m["month"]: (m["salary"], m["left"]) for m in rows}

    assert months()["2026-03"] == ("1000.00", "1000.00")
    assert months()["2026-04"] == ("1050.00", "950.00")

    me.post("/profile/salary", json={"monthly_salary": None, "pays_next_month": True})

    # 30 March funds April, 29 April funds May, and the mid-month arrears stay in April.
    assert months() == {
        "2026-03": (None, None),
        "2026-04": ("1050.00", "950.00"),
        "2026-05": ("1000.00", "800.00"),
    }
    year = me.get("/analytics/summary", params={"fy": 2026}).json()
    assert (year["salary"], year["left"]) == ("2050.00", "1750.00")
    april = me.get("/analytics/summary", params={"month": "2026-04"}).json()
    assert april["salary_paid_on"] == "2026-04-10"


def test_december_salary_moves_into_the_new_year(me: TestClient) -> None:
    _upload(me, _account(me), b"Date,Narration,Debit,Credit\n30/12/2026,SALARY SYNTHETIC,,500\n")
    me.post("/profile/salary", json={"monthly_salary": None, "pays_next_month": True})

    january = me.get("/analytics/summary", params={"month": "2027-01"}).json()

    assert (january["salary"], january["expense"]) == ("500.00", "0.00")


def test_entered_salary_stops_after_its_last_month(two_sources: TestClient) -> None:
    two_sources.post("/profile/salary", json={"monthly_salary": "40000", "same_until": "2026-03"})

    rows = two_sources.get("/analytics/months").json()

    assert all(m["salary_source"] != "entered" for m in rows if m["month"] > "2026-03")
    # Naming only the amount leaves the end month as it was.
    kept = two_sources.post("/profile/salary", json={"monthly_salary": "41000"}).json()
    assert kept["salary_until"] == "2026-03"


def test_upcoming_months_run_to_the_end_month(me: TestClient) -> None:
    assert me.get("/analytics/upcoming").json()["months"] == []
    today = date.today()
    end = f"{today.year + 1}-{today.month:02d}"
    me.post("/profile/salary", json={"monthly_salary": "100.10", "same_until": end})

    body = me.get("/analytics/upcoming").json()

    assert (body["months"][0], body["months"][-1]) == (f"{today:%Y-%m}", end)
    assert (len(body["months"]), body["total"]) == (13, "1301.30")


@pytest.mark.parametrize("month", ["2027", "2027-13", "April"])
def test_a_bad_end_month_is_rejected(me: TestClient, month: str) -> None:
    body = {"monthly_salary": "1", "same_until": month}

    assert me.post("/profile/salary", json=body).status_code == 422


def _expense(client: TestClient, **extra) -> dict:
    body = {"amount": "250.50", "what": "Chai and snacks", "spent_on": "2026-11-20"} | extra
    response = client.post("/expenses", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_a_hand_added_expense_counts_like_any_other(loaded: TestClient) -> None:
    before = loaded.get("/analytics/summary", params={"month": "2026-11"}).json()

    added = _expense(loaded, category_id=_category(loaded, "Food & Dining"))

    assert (added["manual"], added["category_name"], added["transaction_type"]) == (
        True,
        "Food & Dining",
        "EXPENSE",
    )
    after = loaded.get("/analytics/summary", params={"month": "2026-11"}).json()
    assert Decimal(after["expense"]) - Decimal(before["expense"]) == Decimal("250.50")
    assert after["counts"]["added"] == 1
    assert [
        t["raw_description"]
        for t in loaded.get("/transactions", params={"view": "added"}).json()["items"]
    ] == ["Chai and snacks"]


def test_cash_from_the_atm_is_not_counted_twice(loaded: TestClient) -> None:
    before = loaded.get("/analytics/summary", params={"month": "2026-11"}).json()

    cash = _expense(loaded, paid_with="CASH", from_withdrawn_cash=True)
    other = _expense(loaded, paid_with="CASH", from_withdrawn_cash=False, what="Found cash")

    after = loaded.get("/analytics/summary", params={"month": "2026-11"}).json()
    assert cash["paid_from_cash"] and not other["paid_from_cash"]
    # Only the entry that did not come from a withdrawal adds to spending.
    assert Decimal(after["expense"]) - Decimal(before["expense"]) == Decimal("250.50")
    assert after["cash_logged"] == "250.50"
    names = [
        r["name"] for r in loaded.get("/analytics/categories", params={"month": "2026-11"}).json()
    ]
    assert names.count("Uncategorised") <= 1


def test_a_card_expense_goes_on_the_card(me: TestClient) -> None:
    added = _expense(me, paid_with="CARD")

    assert added["on_card"] is True
    kinds = {a["account_type"] for a in me.get("/accounts").json()}
    assert kinds == {"CREDIT_CARD"}


def test_an_expense_needs_a_sensible_date_amount_and_category(loaded: TestClient) -> None:
    income = _category(loaded, "Salary")
    base = {"amount": "10", "what": "x", "spent_on": "2026-11-20"}

    assert loaded.post("/expenses", json=base | {"spent_on": "2099-01-01"}).status_code == 422
    assert loaded.post("/expenses", json=base | {"amount": "0"}).status_code == 422
    assert loaded.post("/expenses", json=base | {"what": "  "}).status_code == 422
    assert loaded.post("/expenses", json=base | {"category_id": income}).status_code == 422


def test_an_expense_is_suggested_a_category(me: TestClient) -> None:
    assert _expense(me, what="Swiggy dinner")["category_name"] == "Food & Dining"


def test_only_hand_added_expenses_can_be_deleted(loaded: TestClient) -> None:
    mine = _expense(loaded)
    imported = _find(loaded, "ATM")

    assert loaded.delete(f"/expenses/{imported['id']}").status_code == 404
    assert loaded.delete(f"/expenses/{mine['id']}").status_code == 204
    assert loaded.get("/transactions", params={"view": "added"}).json()["total"] == 0


def test_matching_expenses_are_offered_and_merged(loaded: TestClient) -> None:
    grocer = _find(loaded, "BIGBASKET")
    entry = _expense(
        loaded,
        amount=grocer["amount"],
        what="Fruit and veg",
        spent_on=grocer["transaction_date"],
        category_id=_category(loaded, "Health"),
    )
    month = grocer["transaction_date"][:7]
    before = loaded.get("/analytics/summary", params={"month": month}).json()["expense"]

    matches = loaded.get("/expenses/matches").json()
    assert [(m["expense"]["id"], m["statement"]["id"]) for m in matches] == [
        (entry["id"], grocer["id"])
    ]
    assert (
        loaded.post(
            f"/expenses/{entry['id']}/merge", json={"statement_id": grocer["id"]}
        ).status_code
        == 204
    )

    merged = _find(loaded, "BIGBASKET")
    assert (merged["category_name"], merged["manual"]) == ("Health", False)
    assert loaded.get("/expenses/matches").json() == []
    # The payment is counted once: the entry went and the statement row stayed.
    after = loaded.get("/analytics/summary", params={"month": month}).json()["expense"]
    assert Decimal(after) == Decimal(before) - Decimal(entry["amount"])


def test_a_dismissed_match_is_not_offered_again(loaded: TestClient) -> None:
    grocer = _find(loaded, "BIGBASKET")
    entry = _expense(
        loaded, amount=grocer["amount"], what="Another shop", spent_on=grocer["transaction_date"]
    )

    assert loaded.post(f"/expenses/{entry['id']}/not-matched").status_code == 204

    assert loaded.get("/expenses/matches").json() == []
    assert loaded.get("/transactions", params={"view": "added"}).json()["total"] == 1


def test_one_statement_row_matches_one_expense(loaded: TestClient) -> None:
    grocer = _find(loaded, "BIGBASKET")
    args = {"amount": grocer["amount"], "spent_on": grocer["transaction_date"]}
    _expense(loaded, what="First", **args)
    _expense(loaded, what="Second", **args)

    assert len(loaded.get("/expenses/matches").json()) == 1


def test_another_user_cannot_touch_my_expenses(me: TestClient) -> None:
    mine = _expense(me)
    other = _sign_up(TestClient(app), "ravi@example.com")

    assert other.delete(f"/expenses/{mine['id']}").status_code == 404
    assert other.post(f"/expenses/{mine['id']}/not-matched").status_code == 404
    assert other.get("/transactions", params={"view": "added"}).json()["total"] == 0


def test_money_flow_splits_the_salary_into_where_it_went(client: TestClient) -> None:
    me = _sign_up(client, "asha@example.com")
    assert _upload(me, _account(me), SAMPLE).status_code == 201

    flow = me.get("/analytics/flow", params={"month": "2026-11"}).json()
    figures = me.get("/analytics/summary", params={"month": "2026-11"}).json()

    parts = flow["parts"]
    assert Decimal(flow["salary"]) == Decimal(figures["salary"])
    assert {p["kind"] for p in parts} <= {"spending", "invested", "left", "overspent"}
    spending = sum(Decimal(p["amount"]) for p in parts if p["kind"] == "spending")
    assert spending == Decimal(figures["expense"])
    invested = [p for p in parts if p["kind"] == "invested"]
    assert sum(Decimal(p["amount"]) for p in invested) == Decimal(figures["invested"])
    left = next(p for p in parts if p["kind"] in ("left", "overspent"))
    assert Decimal(left["amount"]) == abs(Decimal(figures["left"]))
    # Everything the salary became adds back up to the salary when nothing is overspent.
    if left["kind"] == "left":
        assert spending + sum(Decimal(p["amount"]) for p in invested) + Decimal(
            left["amount"]
        ) == Decimal(flow["salary"])
