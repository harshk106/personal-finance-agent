# Architecture — Personal Finance AI

**Status:** Living document · **Last updated:** 2026-12-03 (Day 1)

## 1. Approach

A **modular monolith** with an event-driven ingestion pipeline and a separate agent orchestration
layer. No microservices: one deployable backend, with clear module boundaries so future products
(Wealth, Research, Goals) can be added without a rewrite.

```mermaid
flowchart TB
    subgraph Clients
        WEB[Next.js web app]
        WA[WhatsApp via Meta Cloud API]
    end

    subgraph Backend[FastAPI backend]
        GW[API layer: auth, user context, validation, rate limiting]
        FIN[Financial services: accounts, transactions, categories, budgets, analytics]
        ING[Ingestion services: CSV, Excel, PDF, validation, dedup]
        AG[Agent services: LangGraph, intent routing, tools, memory]
        NOT[Notification services: budgets, recurring, insights]
    end

    subgraph Data
        PG[(PostgreSQL)]
        S3[(Object storage: encrypted statements)]
        RD[(Redis: cache + Celery broker)]
        AU[(Audit events and logs)]
    end

    WEB --> GW
    WA --> GW
    GW --> FIN & ING & AG & NOT
    AG --> FIN
    ING --> PG & S3
    FIN --> PG
    NOT --> PG
    ING -. background jobs .-> RD
    GW --> AU
```

## 2. Technology stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | Next.js + TypeScript + Tailwind | Dashboard and chat |
| Backend | FastAPI (Python 3.12, managed with uv) | APIs and business logic |
| Agent framework | LangGraph | Conversational workflows |
| LLM | Amazon Bedrock or another provider (TBD) | Language understanding only |
| Database | PostgreSQL 16 | Source of truth for financial records |
| ORM / migrations | SQLAlchemy 2 + Alembic | Models and schema migrations |
| Data processing | Pandas | CSV and Excel parsing |
| PDF processing | PyMuPDF / pdfplumber | Statement extraction |
| Background jobs | Celery + Redis | Imports and scheduled tasks |
| File storage | S3-compatible storage | Uploaded documents (encrypted) |
| Messaging | Meta WhatsApp Cloud API | Secondary interface |
| Deployment | Docker + AWS | Hosting |
| Testing | Pytest (+ golden-set evals) | Unit, integration, accuracy |

No pgvector in v1. Transactions are structured; SQL matters more than vector search.

## 3. Backend layout

```
backend/app/
├── api/routes/   HTTP routes only: parse request, call a service, shape the response
├── core/         settings, security, logging
├── db/           engine, session, base metadata, RLS helpers
├── models/       SQLAlchemy ORM models
├── schemas/      Pydantic request/response models
├── services/     deterministic business logic and SQL (the only place figures are computed)
├── ingestion/    parsers, normalisation, fingerprinting, dedup
├── agents/       LangGraph graph and tool adapters that call services
└── main.py       app factory and router registration
```

**Dependency rule:** `api` → `services` → `models/db`. `agents` call `services` through typed tool
wrappers, never the database directly. `ingestion` writes through services.

## 4. Key design decisions

| # | Decision | Rationale |
|---|---|---|
| D1 | Modular monolith | Lower ops cost for a small team; boundaries kept in code |
| D2 | One primary agent with a fixed tool set | Predictable, testable; no autonomous multi-agent sprawl |
| D3 | Tools are deterministic Python + SQL; no LLM-generated SQL | Figures must be exact and traceable |
| D4 | WhatsApp is an interface, not a separate agent | One financial system, one set of rules |
| D5 | Money as `NUMERIC(18,2)`, never float | Precision |
| D6 | Direction (CREDIT/DEBIT) separate from type (INCOME/EXPENSE/TRANSFER/REFUND/FEE) | Transfers never count as spending |
| D7 | Idempotent imports via transaction fingerprint + source identifiers | Re-upload never double counts |
| D8 | App-level authorisation plus Postgres RLS as a second safeguard | Defence in depth for isolation |
| D9 | Keep raw descriptions alongside normalised fields | Allow re-classification without data loss |

## 5. Agent workflow (Week 4)

```mermaid
flowchart LR
    Q[User query] --> A[Authenticate] --> C[Load user context] --> I[Classify intent]
    I --> E[Expense tools] & AC[Account tools] & B[Budget tools] & T[Transaction tools]
    E & AC & B & T --> V[Validate tool results] --> G[Grounded response] --> S[Save conversation] --> R[Return]
```

Tools: `get_account_summary`, `get_transactions`, `get_expense_summary`, `get_category_breakdown`,
`compare_expenses`, `get_monthly_income`, `get_recurring_transactions`, `get_budget_status`,
`categorize_transaction`, `generate_financial_report`. When data is insufficient the agent says so.

## 6. WhatsApp flow (V1.1)

User message → Meta Cloud API → FastAPI webhook (signature verification, idempotency, replay
protection) → resolve a **verified, explicitly linked** user → same finance agent → formatted reply.
Proactive messages use approved templates; previews avoid sensitive details and link to the web app.

## 7. Security baseline

- Synthetic data in development; separate personal repo, infra and credentials from employer work.
- Encrypted uploads, short-lived signed URLs, no full account numbers or statement content in logs.
- Every API route and agent tool scoped to the authenticated user.
- Audit events for imports, edits and agent actions. Account and data deletion supported.
- Account Aggregator (RBI) integration only via a regulated partner after legal assessment.

## 8. Current state

- `GET /health` served by FastAPI; CORS allows the Next.js dev origin.
- Postgres 16 via `infrastructure/docker-compose.yml` (host port 5433).
- SQLAlchemy engine and per-request sessions in `app/db/`; `GET /health/db` checks connectivity.
- Initial migration: six core tables with Row-Level Security; the app uses a restricted role.
- Authentication API: `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/me`. Argon2 password
  hashes; a signed token in an HttpOnly, SameSite=Lax cookie that points to a revocable row in
  `auth_sessions`; origin check on state-changing requests; failed logins limited per process.
- Statement import (CSV, XLSX) runs inside the request; the uploaded file is not stored.
- Services for accounts, categories, imports, transactions and analytics; totals are computed only
  in `services/analytics.py`; it shares its conditions with the transaction list through
  `services/filters.py`.
- Next.js screens: sign in, register, dashboard with charts, user guide. Charts are plain HTML/CSS.
- No AI assistant, WhatsApp, PDF import, budgets or background jobs yet.
- Next.js landing page calls `/health` and shows backend status.
