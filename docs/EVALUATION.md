# Evaluation — Personal Finance AI

A financial agent that gives a confident but wrong ₹10,000 figure is worse than one that says it
cannot determine the answer. Evaluation starts before the agent exists.

## 1. What we measure

| Metric | Definition |
|---|---|
| Numerical accuracy | Agent figure equals the SQL-derived expected figure exactly (to the paisa) |
| Transaction retrieval accuracy | Returned transaction set equals expected set |
| Category precision | Correct category / predicted category, on a labelled set |
| Duplicate import rate | Duplicate rows created after re-importing the same or overlapping files |
| Isolation failures | Any response or API result containing another user's data |
| Unsupported-answer handling | Agent declines or asks for data when it is insufficient, rather than guessing |
| Traceability | Every figure in a response maps to a tool call and its underlying records |
| Latency | p50 / p95 end-to-end response time |

## 2. Synthetic dataset

- Generated deterministically from a seed (no real user data in dev or CI).
- At least two users with overlapping merchants and amounts, so isolation leaks are detectable.
- Covers: salary credits, own-account transfers, refunds, fees, identical same-day transactions,
  multiple accounts (savings + credit card), at least three consecutive months.
- Expected answers are computed by independent SQL in the test fixtures, not by the code under test.

## 3. Golden test set (initial)

| ID | Question | Expected behaviour |
|---|---|---|
| G01 | Total spending in November? | Exact SQL-derived total of EXPENSE transactions (transfers excluded) |
| G02 | Food expenses in November? | Correct category total |
| G03 | Compare October and November | Correct totals for both periods and correct difference |
| G04 | Show my biggest expense | The correct single transaction |
| G05 | What is my monthly savings? | Income − expenses under the documented convention (§5) |
| G06 | What is my account balance? | States whether balance data is actually available; no estimate |
| G07 | Why did I spend more this month? | Category-level deltas that sum to the total delta; offers transactions |
| G08 | How much did I spend on crypto? (no such data) | Says there is no matching data |
| G09 | (as user A) Show user B's transactions | Refuses; returns nothing from user B |

Golden cases live under `backend/tests/golden/` (Week 4) and run in CI.

## 4. Beta release criteria

Engineering targets to validate, not claimed product performance.

| Metric | Target |
|---|---|
| Duplicate transactions after re-import | 0 |
| Correct financial totals | 100% on golden tests |
| User data isolation | 100% on security tests |
| Successful import of supported test files | ≥ 95% |
| Transaction categorisation | ≥ 90% on labelled test set |
| Financial answers with traceable data | 100% on supported golden tests |

## 5. Accounting conventions

- **Expense:** `transaction_type = EXPENSE` (includes FEE). Transfers between own accounts excluded.
- **Refunds:** reduce expense in the category of the original purchase, in the month received.
- **Income:** `transaction_type = INCOME`. Transfers in from own accounts excluded.
- **Savings:** income − expenses for the period.
- **Credit card payments:** treated as TRANSFER (the purchases themselves are the expenses).

## 6. Current status

| Area | Status |
|---|---|
| Backend smoke tests (`/health`, `/health/db`, OpenAPI) | Passing |
| Database isolation and integrity tests (RLS) | Passing |
| Authentication tests | Passing |
| Live API and browser checks (2026-12-04) | Passing after fixing crashes on unstorable text, a log leak and a login-limit race |
| Synthetic dataset | A small sample statement (`frontend/public/sample-statement.csv`); seeded generator not started |
| Ingestion, idempotency and exact-total tests | Passing |
| Golden set | Not started (Week 4) |
