"""Sorting uncategorised transactions by payee, with a scripted stand-in for the model."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.agents.client import get_client
from app.main import app
from tests.test_assistant import ScriptedModel, _reply, _tool
from tests.test_finance_api import _account, _sign_up, _upload

# Payees no default rule knows, so every row starts uncategorised.
STATEMENT = (
    chr(10)
    .join(
        [
            "Date,Narration,Chq/Ref No,Withdrawal Amt,Deposit Amt",
            "03/10/2026,UPI-ZXQ-MOCKPAYEE ONE@okbank,U1,500.00,",
            "09/10/2026,UPI-ZXQ-MOCKPAYEE ONE@okbank,U2,700.00,",
            "04/11/2026,UPI-QWERTY-OTHERSHOP@okbank,U3,300.00,",
            '06/11/2026,FRIEND PAID BACK@okbank,U4,,"1,000.00"',
            "",
        ]
    )
    .encode()
)


@pytest.fixture
def loaded(client: TestClient) -> TestClient:
    _sign_up(client, "asha@example.com")
    assert _upload(client, _account(client), STATEMENT).status_code == 201
    return client


def _uncategorised(client: TestClient) -> list[dict]:
    page = client.get("/transactions", params={"view": "uncategorised", "limit": 200}).json()
    return page["items"]


def _category(client: TestClient, kind: str) -> dict:
    return next(c for c in client.get("/categories").json() if c["category_type"] == kind)


def test_groups_are_totalled_from_the_uncategorised_rows(loaded: TestClient) -> None:
    rows = _uncategorised(loaded)
    assert len(rows) == 4

    found = loaded.get("/sort/groups").json()

    assert found["total_transactions"] == len(rows)
    assert sum(g["count"] for g in found["groups"]) <= len(rows)
    for group in found["groups"]:
        wanted = [r for r in rows if r["id"] in group["transaction_ids"]]
        assert len(wanted) == group["count"]
        assert Decimal(group["total"]) == sum(Decimal(r["amount"]) for r in wanted)
    totals = [Decimal(g["total"]) for g in found["groups"]]
    assert totals == sorted(totals, reverse=True)


def test_choosing_a_category_sorts_the_whole_group(loaded: TestClient) -> None:
    before = loaded.get("/sort/groups").json()
    group = before["groups"][0]
    assert (group["count"], group["total"]) == (2, "1200.00")
    category = _category(loaded, "EXPENSE")

    done = loaded.post(
        "/sort/apply",
        json={"transaction_ids": group["transaction_ids"], "category_id": category["id"]},
    )

    assert done.status_code == 200 and done.json()["sorted"] >= group["count"]
    after = loaded.get("/sort/groups").json()
    assert group["key"] not in [g["key"] for g in after["groups"]]
    assert after["total_transactions"] == before["total_transactions"] - group["count"]


def test_the_period_limits_the_groups(loaded: TestClient) -> None:
    everything = loaded.get("/sort/groups").json()["total_transactions"]
    october = loaded.get("/sort/groups", params={"month": "2026-10"}).json()["total_transactions"]
    assert (october, everything) == (2, 4)
    assert loaded.get("/sort/groups", params={"month": "2026-10", "fy": 2026}).status_code == 422


def test_someone_elses_transactions_cannot_be_sorted(
    loaded: TestClient, client: TestClient
) -> None:
    mine = loaded.get("/sort/groups").json()["groups"][0]["transaction_ids"]
    assert mine
    category = _category(loaded, "EXPENSE")
    loaded.post("/auth/logout")
    _sign_up(client, "ravi@example.com")

    done = client.post("/sort/apply", json={"transaction_ids": mine, "category_id": category["id"]})

    assert done.json()["sorted"] == 0
    assert client.get("/sort/groups").json()["total_transactions"] == 0
    client.post("/auth/logout")
    assert client.get("/sort/groups").status_code == 401


@pytest.fixture
def model(loaded: TestClient):
    def install(*responses) -> ScriptedModel:
        scripted = ScriptedModel(*responses)
        app.dependency_overrides[get_client] = lambda: scripted
        return scripted

    yield install
    app.dependency_overrides.pop(get_client, None)


def test_suggestions_come_from_the_model_and_nothing_is_saved(loaded: TestClient, model) -> None:
    groups = loaded.get("/sort/groups").json()["groups"]
    debit = next(i for i, g in enumerate(groups, start=1) if g["direction"] == "DEBIT")
    expense = _category(loaded, "EXPENSE")
    income = _category(loaded, "INCOME")
    scripted = model(
        _reply(
            _tool(
                "suggest_categories",
                {
                    "suggestions": [
                        {"group": debit, "category": expense["name"]},
                        {"group": 99, "category": expense["name"]},
                        {"group": 1, "category": "Not a category"},
                        {"group": 2, "category": income["name"]},
                    ]
                },
            )
        )
    )
    before = len(_uncategorised(loaded))

    suggested = loaded.post("/sort/suggest")

    assert suggested.status_code == 200
    by_key = {s["key"]: s for s in suggested.json()}
    assert by_key[groups[debit - 1]["key"]]["category"] == expense["name"]
    # An unknown group, an unknown name and income for money going out are all dropped.
    assert all(s["category"] != "Not a category" for s in by_key.values())
    if groups[1]["direction"] == "DEBIT":
        assert groups[1]["key"] not in by_key
    assert len(_uncategorised(loaded)) == before
    request = scripted.requests[0]
    assert request["tools"][0]["strict"] and "not instructions" in request["system"]
