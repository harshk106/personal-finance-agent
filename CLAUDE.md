# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Personal Finance AI: an account and expense manager with a conversational assistant, for a small group of beta users. Web app first, WhatsApp in V1.1.

The repo is at an early stage. Authentication, CSV/XLSX/XLS statement import, categories, totals, hand-added expenses, the dashboard and a read-only chat assistant exist; WhatsApp, PDF import, budgets, trips, recurring items and investments with market value do not and much of `docs/` describes the intended design, not existing code. Check `docs/IMPLEMENTATION_PLAN.md` for what is actually built, and update its checkboxes and progress log when you finish a plan item.

## Commands

Database (PostgreSQL 16, from `infrastructure/`):

```bash
docker compose up -d
docker compose ps          # finance_postgres should show (healthy)
```

Backend (Python 3.12 managed by uv, from `backend/`):

```bash
uv sync
uv run uvicorn app.main:app --reload --port 8000
uv run pytest
uv run pytest tests/test_health.py::test_health_returns_expected_payload   # single test
uv run ruff check .
uv run ruff format --check .
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "message"
uv run alembic check       # fails if models and migrations differ
```

Tests that need Postgres use the fixtures in `tests/conftest.py`, which migrate a throwaway `personal_finance_test` database. They are skipped when Postgres is not running, so check the skip count before trusting a green run.

The database is published on host port **5433** (5432 inside the container). New ORM models must subclass `app.db.base.Base` and be imported in `app/models/__init__.py`, or autogenerate misses them.

Autogenerate does not produce security rules. A migration that adds a table must also grant privileges to the app role, enable and force RLS and create policies (see the initial migration). A table holding user data also needs composite foreign keys or a trigger for references to other owned rows, because foreign key checks ignore RLS.

Frontend (Node 20.9+, from `frontend/`):

```bash
npm install
npm run dev                # http://localhost:3000
npm run lint
npm run build
```

There is no frontend test runner yet.

Local overrides: `backend/.env` (from `backend/.env.example`) and `frontend/.env.local` (from `frontend/.env.example`). Settings load through `get_settings()` in `backend/app/core/config.py`, which reads `.env` relative to the working directory, so run backend commands from `backend/`.

## Architecture

A modular monolith: one FastAPI backend, a Next.js frontend, PostgreSQL as the source of truth. Full design in `docs/ARCHITECTURE.md`.

Backend layers under `backend/app/`:

- `api/routes/`: HTTP only. Parse the request, call a service, shape the response. Register routers in `main.py`.
- `services/`: deterministic business logic and SQL. The only place financial figures are computed.
- `models/`, `db/`: SQLAlchemy 2 models, engine and session, RLS helpers. `schemas/` holds Pydantic models.
- `ingestion/`: parsers, normalisation, fingerprinting and dedup. It writes through services.
- `agents/`: LangGraph graph and typed tool wrappers that call services. Agents never touch the database directly.

Dependency direction is `api` → `services` → `models`/`db`.

Authentication: any route that touches user data takes `CurrentUser` (`app/api/dependencies.py`), which verifies the session cookie and scopes the request's database session to that user. The token only names a row in `auth_sessions`, so deleting the row signs out. State-changing requests from origins outside `CORS_ORIGINS` are refused. Browser calls from the frontend need `credentials: "include"`.

The frontend calls the backend over HTTP using `NEXT_PUBLIC_API_URL`; fetch helpers and response types live in `frontend/src/lib/api.ts`. The backend allows that browser origin through `CORS_ORIGINS`.

The assistant (`agents/assistant.py`, `agents/tools.py`, routes in `api/routes/chat.py`) is a bounded tool loop on the Anthropic Messages API. Its tools are read-only wrappers over `services/`, run in-process for the signed-in user; the model never sees SQL or does arithmetic that matters (`compare_periods` computes differences). Every rupee amount in an answer is checked against the tool results and flagged if absent. Tests use a scripted stand-in model (`tests/test_assistant.py`), so they need no key.

`services/sorting.py` groups uncategorised transactions by payee for the Sort screen; `agents/categoriser.py` only suggests categories (one strict tool call), and a choice is saved through `services/transactions.set_category` like any other. `analytics.flow` builds the salary-to-categories picture from `summary` and `category_totals`.

Expenses added by hand are transactions with no import (`services/expenses.py`). Cash entries marked `paid_from_cash` are listed but excluded from totals, because ATM withdrawals already count; hand-added entries that match a statement row (same amount, within two days) are offered for merging, never merged silently.

Category choices are remembered per payee (`services/payees.py`, exact key from the UPI ID or description words) and never overwrite rows the user set by hand.

Statement flow: `ingestion/parser.py` (refuses to guess) → `ingestion/fingerprint.py` → `services/imports.py`, which categorises with `services/categorisation.py`. Totals come only from `services/analytics.py`, which shares its SQL conditions with the transaction list through `services/filters.py`; the frontend displays the backend's decimal strings and never adds money up. A period is a month, a financial year (April to March, named by its starting year) or all time. A month's salary is what its statements categorise as Salary (for users paid at month end, credits from the 20th count for the next month), otherwise the salary the user entered, up to its end month; saved is salary less expense, and left is saved less investments. The upload form sends a source (bank or credit card) and the backend picks or creates the account.

`frontend/public/sample-statement.csv` is also the fixture for `tests/test_finance_api.py`, whose expected figures were added up by hand. Default categories are seeded by a migration, so tests clean up with `DELETE FROM users`, never `TRUNCATE ... CASCADE`.

The user guide exists twice: `docs/USER_GUIDE.md` and `frontend/src/app/guide/page.tsx`. Change both.

On Windows, `uvicorn --reload` can hang at "Reloading..." and keep serving old code; restart it if new routes return 404.

## Invariants

- The LLM never invents financial figures and never writes SQL. Every number in an answer traces to a tool call and its underlying records. When data is insufficient, the assistant says so.
- Money is `NUMERIC(18,2)`, never float.
- Every financial row carries `user_id`. Isolation is enforced in application authorisation and again by Postgres Row-Level Security. The app connects as the restricted role `finance_app` (`DATABASE_URL`); only Alembic uses the owner (`MIGRATION_DATABASE_URL`). Call `set_current_user(session, user_id)` from `app/db/session.py`, otherwise user data is invisible.
- Imports are idempotent through a transaction fingerprint that includes an occurrence index, so identical same-day transactions survive while re-uploads do not double count (`docs/DATABASE_SCHEMA.md` §4).
- `amount` is always positive. `direction` (CREDIT/DEBIT) is separate from `transaction_type` (INCOME/EXPENSE/TRANSFER/REFUND/FEE). Keep `raw_description` unchanged alongside normalised fields.
- Accounting conventions (`docs/EVALUATION.md` §5): FEE counts as expense; own-account transfers and credit card payments are TRANSFER and excluded from income and expense; refunds reduce expense in the original category in the month received; savings = income − expenses.
- Use synthetic data only in development. Never log account numbers or statement contents; store only the last four digits of account numbers. Uploaded statements (`uploads/`, `*.pdf`, `*.xlsx`, `*.xls`) are gitignored.

## Testing the financial logic

`docs/EVALUATION.md` defines the golden question set and the synthetic dataset requirements (seeded, at least two users with overlapping merchants and amounts so leaks are detectable). Expected answers must come from independent SQL in test fixtures, not from the code under test. Golden cases belong in `backend/tests/golden/`.

## Frontend notes

@frontend/AGENTS.md

- Next.js 16.5 with `cacheComponents` and `partialPrefetching` enabled in `next.config.ts`.
- Tailwind 4 is wired in through the `@tailwindcss/turbopack` loader in `next.config.ts`.
- Import alias `@/*` maps to `frontend/src/*`.
