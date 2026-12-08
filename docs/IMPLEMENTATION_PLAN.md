# Implementation Plan — Personal Finance AI

Six-week plan to a private beta. A proposed schedule, not a promise of production readiness.

**Way of working, per module:** define requirements → implement → write tests → validate output →
review architecture → move on. Do not build agents before the data foundation is solid.

## Week 1 — Foundation
Deliverable: a user can sign in and view their empty financial dashboard.

- [x] Create repository and monorepo structure
- [x] Python 3.12 environment with uv
- [x] FastAPI dependencies installed
- [x] FastAPI app with `/health` endpoint and tests
- [x] PostgreSQL 16 via Docker Compose
- [x] PostgreSQL container health verified
- [x] Next.js + TypeScript frontend with landing page
- [x] Frontend and backend running together (landing page shows backend health)
- [x] README setup instructions
- [x] Day 2: SQLAlchemy engine/session + Alembic wired to Postgres, DB health check
- [x] Initial migration: users, financial_accounts, categories, import_jobs, transactions, audit_events
- [x] RLS policies and a non-superuser app role
- [x] User authentication (registration, login, session/JWT) — API only; screens come with the dashboard
- [ ] Invite-only registration (required before anyone else can reach the app)
- [ ] Password reset
- [x] Dashboard page behind auth, with sign-in and register screens
- [ ] Synthetic transaction dataset generator

## Week 2 — Financial ingestion
Deliverable: a user can upload a statement and see imported transactions.

- [x] CSV parser · [x] Excel parser · [ ] PDF statement parser
- [x] Transaction normalisation · [x] Fingerprinting and duplicate detection
- [x] Import validation and error reporting · [ ] Encrypted file storage (files are not kept yet)
- [x] Undo or delete an import
- [ ] Celery + Redis for background imports

## Week 3 — Financial analytics
Deliverable: a working expense manager without AI.

- [x] Rule-based expense categorisation · [ ] Merchant normalisation
- [x] Monthly expense summaries · [x] Income and cash-flow calculations
- [x] Category analytics · [x] Dashboard charts · [ ] Basic budgets
- [x] Custom categories and user guide

## Dashboard redesign (agreed 2026-12-05)
Everything on one screen, then divided. "Year" is the financial year, April to March.

- [x] Stage 1: one activity list, upload by bank or credit card (no account form), month,
      financial year and all-time views, invested and left-over totals, credit card division
- [x] Salary block, savings (bank balance), manual categorising and remembered payees
- [x] Stage 2: add daily expenses by hand, with a merge prompt for matching statement rows
- [ ] Stage 3: trips, totalled apart from daily spending
- [ ] Stage 4: recurring expenses, including SIPs
- [ ] Stage 5: market investments with current value (mutual fund NAV source to be checked;
      share prices entered by the user at first)

## Week 4 — AI assistant
Deliverable: users ask financial questions and get accurate, traceable answers.

- [ ] LangGraph integration (not used: a plain tool loop on the Messages API) · [x] Tool definitions over services · [ ] Intent classification
- [x] Grounded answer generation (amounts checked against tool results) · [x] Conversation persistence · [ ] Golden-set evaluation in CI

## Week 5 — WhatsApp and automation
Deliverable: the same assistant over WhatsApp.

- [ ] Meta developer setup · [ ] Webhook with signature verification and idempotency
- [ ] Verified account linking · [ ] Message routing · [ ] Scheduled notifications

## Week 6 — Beta
Deliverable: private beta release.

- [ ] Invite friends · [ ] Synthetic or properly consented data only
- [ ] Fix ingestion and categorisation issues · [ ] Security testing · [ ] UX polish
- [ ] Monitoring of failures and feedback

## Progress log

| Date | Work | Notes |
|---|---|---|
| 2026-12-03 | Day 1 foundation | Monorepo, FastAPI health + tests, Postgres 16 compose, Next.js landing, docs |
| 2026-12-03 | Day 2 database wiring | SQLAlchemy engine/session, Alembic (no migrations yet), `/health/db`; local Postgres on host port 5433 |
| 2026-12-04 | Initial schema and RLS | Six tables, `finance_app` role, isolation tests on a throwaway database |
| 2026-12-04 | Authentication API | Own email/password login, Argon2 hashes, revocable sessions in an HttpOnly cookie |
| 2026-12-04 | Statement upload to dashboard | CSV/XLSX import, rule-based and custom categories, monthly and category charts, user guide |
| 2026-12-05 | Undo an upload | `DELETE /imports/{id}` removes the upload and the rows it added; recent uploads list on the dashboard |
| 2026-12-05 | Dashboard redesign, stage 1 | Single activity list, period views, upload by source, `/analytics/summary` |
| 2026-12-05 | Old Excel statements | `.xls` import, including tab-separated files with that name |
| 2026-12-05 | Salary, savings and payees | `/profile`, `payee_rules`, balance read from statements; category saves moved to POST; query strings kept out of access logs |
| 2026-12-05 | Salary view and new layout | Overview, Transactions and Manage sections; each month's salary split into spent, invested and left over, by category |
| 2026-12-05 | Salary timing | Month-end pay can count for the next month; entered salary has an end month; expected months shown |
| 2026-12-06 | Add expense | Hand-added expenses with cash handling, and merge prompts for statement matches |
| 2026-12-07 | Ask assistant | Read-only chat over the user's own figures; scripted-model tests; not yet tried against the real model |
