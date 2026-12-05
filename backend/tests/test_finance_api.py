"""Upload to totals, end to end. Expected figures are added up by hand from the sample file."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.routes.finance import MAX_UPLOAD_BYTES
from app.main import app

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
        {"month": "2026-10", "income": "80000.00", "expense": "23719.50", "savings": "56280.50"},
        {"month": "2026-11", "income": "80212.00", "expense": "29347.95", "savings": "50864.05"},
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

    changed = loaded.patch(f"/transactions/{atm['id']}", json={"category_id": transfer})

    assert changed.json()["transaction_type"] == "TRANSFER"
    assert loaded.get("/analytics/months").json()[1]["expense"] == "26347.95"


def test_money_out_cannot_be_income(loaded: TestClient) -> None:
    salary = _category(loaded, "Salary")

    response = loaded.patch(f"/transactions/{_find(loaded, 'ATM')['id']}",
                            json={"category_id": salary})  # fmt: skip

    assert response.status_code == 422


def test_custom_categories(loaded: TestClient) -> None:
    body = {"name": "Chai", "category_type": "EXPENSE"}
    created = loaded.post("/categories", json=body)
    assert created.status_code == 201
    assert loaded.post("/categories", json=body | {"name": "chai"}).status_code == 409
    assert loaded.post("/categories", json=body | {"name": "rent"}).status_code == 409

    tea = _find(loaded, "TEA")
    loaded.patch(f"/transactions/{tea['id']}", json={"category_id": created.json()["id"]})

    rows = loaded.get("/analytics/categories", params={"month": "2026-11"}).json()
    assert {"Chai": "50.00"}.items() <= {r["name"]: r["amount"] for r in rows}.items()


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
    patch = other.patch(f"/transactions/{mine['id']}", json={"category_id": None})
    assert patch.status_code == 404

    other_account = _account(other)
    _upload(other, other_account)
    theirs = _find(other, "ATM")
    steal = other.patch(f"/transactions/{theirs['id']}", json={"category_id": private["id"]})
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
