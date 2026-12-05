# Personal Finance AI

**Your money, one intelligent assistant.**

A personal account and expense manager with a conversational AI assistant, built for a small group
of beta users. Web app first; WhatsApp follows in V1.1. Every figure the assistant gives comes from
deterministic SQL over the user's own transactions. The LLM never invents numbers.

## Repository layout

```
personal-finance-ai/
├── backend/          FastAPI app (Python 3.12, uv)
│   ├── app/          api/routes, core, db, models, schemas, services, agents, ingestion
│   ├── tests/
│   └── alembic/      database migrations
├── frontend/         Next.js + TypeScript + Tailwind (App Router, src/)
├── infrastructure/   docker-compose.yml (PostgreSQL 16)
└── docs/             PRD, ARCHITECTURE, DATABASE_SCHEMA, IMPLEMENTATION_PLAN, EVALUATION
```

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 for you)
- Node.js 20.9+ and npm
- Docker with Docker Compose

## Setup

### 1. Database

```bash
cd infrastructure
docker compose up -d
docker compose ps          # finance_postgres should show (healthy)
```

Local development roles (database `personal_finance` on `localhost:5433`):

| Role | Used by | Rights |
|---|---|---|
| `finance_user` | Alembic (`MIGRATION_DATABASE_URL`) | Owner and superuser |
| `finance_app` | The application (`DATABASE_URL`) | Restricted, subject to Row-Level Security |

The first migration creates `finance_app`, so run `uv run alembic upgrade head` before starting the
backend.

### 2. Backend

```bash
cd backend
uv sync                    # creates .venv and installs dependencies
cp .env.example .env       # optional local overrides
uv run alembic upgrade head   # creates the tables and the application role
uv run uvicorn app.main:app --reload --port 8000
```

- Health: http://localhost:8000/health → `{"status":"healthy","application":"personal-finance-ai","version":"0.1.0"}`
- Database health: http://localhost:8000/health/db → 200 when Postgres is reachable, 503 when not
- API docs: http://localhost:8000/docs
- Authentication: `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`

Outside local development, set `ENVIRONMENT` and a private `TOKEN_SECRET`; the app refuses to start
without one. Registration is currently open to anyone who can reach the API.

Migrations (database must be running):

```bash
uv run alembic upgrade head                          # apply migrations
uv run alembic revision --autogenerate -m "message"  # create one from model changes
```

Tests and lint:

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

### 3. Frontend

```bash
cd frontend
npm install
cp .env.example .env.local # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

Open http://localhost:3000. The status pill at the top shows "Backend healthy" when the API is
running.

Lint and build:

```bash
npm run lint
npm run build
```

### Running everything

Use three terminals: `docker compose up -d` in `infrastructure/`, the uvicorn command in
`backend/`, and `npm run dev` in `frontend/`.

## Principles

- PostgreSQL is the source of truth. Money is `NUMERIC(18,2)`, never float.
- Agent tools are deterministic Python services; the LLM never writes SQL.
- Strict per-user isolation: application authorisation plus Postgres Row-Level Security.
- Idempotent imports: re-uploading a statement never double counts.
- Synthetic data in development. Never log account numbers or statement contents.

Beta users should read [the user guide](docs/USER_GUIDE.md).

See `docs/` for the full product and technical design, and `docs/IMPLEMENTATION_PLAN.md` for
progress.
