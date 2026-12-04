# Database Schema — Personal Finance AI

**Status:** §3 tables `users`, `financial_accounts`, `categories`, `import_jobs`, `transactions`, `audit_events` and `auth_sessions` are migrated; the rest is design · **Engine:** PostgreSQL 16 · **Migrations:** Alembic

## 1. Conventions

- Primary keys: `uuid` (`gen_random_uuid()`).
- Every financial row carries `user_id` (FK → `users.id`) and is covered by an RLS policy.
- Money: `NUMERIC(18, 2) NOT NULL`. Never `float`. Currency stored as ISO 4217 code (`CHAR(3)`).
- Timestamps: `timestamptz`, UTC, `created_at`/`updated_at` default `now()`.
- Enumerations as `text` + `CHECK` constraints (easier to evolve than Postgres enums).
- Raw source data preserved; derived fields (merchant, category, type) stored separately.

## 2. Entity relationships

```mermaid
erDiagram
    USERS ||--o{ FINANCIAL_ACCOUNTS : owns
    USERS ||--o{ IMPORT_JOBS : initiates
    USERS ||--o{ CATEGORIES : defines
    USERS ||--o{ BUDGETS : creates
    USERS ||--o{ CONVERSATIONS : has
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ AUDIT_EVENTS : generates
    FINANCIAL_ACCOUNTS ||--o{ TRANSACTIONS : contains
    IMPORT_JOBS ||--o{ TRANSACTIONS : imports
    CATEGORIES ||--o{ TRANSACTIONS : classifies
    CATEGORIES ||--o{ BUDGETS : scopes
    CONVERSATIONS ||--o{ MESSAGES : contains
```

## 3. Tables (v1)

### users
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | text UNIQUE NOT NULL | lower-cased |
| password_hash | text | null if external identity provider |
| full_name | text | |
| phone_number | text | only trusted once verified for WhatsApp linking |
| phone_verified_at | timestamptz | |
| role | text | `USER` / `ADMIN` |
| created_at | timestamptz | |

### auth_sessions
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | carried in the signed session token |
| user_id | uuid FK | |
| expires_at | timestamptz | |
| created_at | timestamptz | |

Deleting a row signs that browser out. The application role has no `UPDATE` on this table.

### financial_accounts
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK | |
| account_name | text | |
| account_type | text | `SAVINGS`, `CURRENT`, `CREDIT_CARD`, `WALLET`, `CASH` |
| institution_name | text | |
| account_number_last4 | text | never store the full number |
| currency | char(3) | default `INR` |
| is_active | boolean | |

### import_jobs
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK | |
| account_id | uuid FK | target account |
| file_name | text | |
| file_type | text | `CSV`, `XLSX`, `PDF` |
| file_sha256 | text | detect identical re-uploads |
| storage_key | text | encrypted object location |
| status | text | `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED` |
| total_rows / successful_rows / failed_rows / duplicate_rows | int | |
| error_report | jsonb | per-row validation errors (no raw sensitive content) |
| created_at / completed_at | timestamptz | |

### categories
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK NULL | NULL = system default category |
| name | text | unique per (user_id, name) |
| category_type | text | `EXPENSE`, `INCOME`, `TRANSFER` |
| parent_id | uuid FK NULL | optional hierarchy |

### transactions
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | uuid FK | |
| account_id | uuid FK | |
| import_id | uuid FK NULL | NULL for manual entries |
| category_id | uuid FK NULL | |
| transaction_date | date | |
| amount | numeric(18,2) | always positive; sign comes from `direction` |
| currency | char(3) | |
| direction | text | `CREDIT` / `DEBIT` |
| transaction_type | text | `INCOME`, `EXPENSE`, `TRANSFER`, `REFUND`, `FEE` |
| raw_description | text | exactly as in source |
| description | text | normalised |
| merchant | text | normalised merchant name (FK to `merchants` later) |
| source_reference | text NULL | bank reference / UTR when available |
| fingerprint | text | deterministic hash, see §4 |
| categorisation_source | text | `RULE`, `MODEL`, `USER` |
| created_at / updated_at | timestamptz | |

Indexes: `(user_id, transaction_date)`, `(user_id, category_id, transaction_date)`,
`UNIQUE (user_id, account_id, fingerprint)`.

### budgets
`id`, `user_id`, `category_id`, `budget_amount numeric(18,2)`, `period` (`MONTHLY`), `start_date`.

### conversations
`id`, `user_id`, `channel` (`WEB`, `WHATSAPP`), `external_thread_id`, `created_at`.

### messages
`id`, `conversation_id`, `role` (`user`, `assistant`, `tool`), `content`, `tool_calls jsonb`,
`created_at`.

### notifications
`id`, `user_id`, `notification_type`, `message`, `status` (`PENDING`, `SENT`, `READ`), `created_at`.

### audit_events
`id`, `user_id`, `actor` (`USER`, `SYSTEM`, `ADMIN`, `AGENT`), `action`, `entity_type`, `entity_id`,
`metadata jsonb` (no sensitive payloads), `created_at`. Append-only.

## 4. Idempotent imports

Fingerprint = SHA-256 over normalised `(account_id, transaction_date, amount, direction,
normalised raw_description, source_reference, occurrence_index)`, where `occurrence_index`
distinguishes legitimate identical transactions within the same statement (e.g. two ₹50 tea
purchases on the same day). Re-importing an overlapping statement matches existing fingerprints and
counts rows as `duplicate_rows` instead of inserting them.

## 5. Row-Level Security

RLS is a second safeguard behind application authorisation. Every table above has it enabled and
forced.

```sql
CREATE POLICY user_isolation ON transactions
  USING      (user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
  WITH CHECK (user_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);
```

- With no user set, queries return no rows and inserts fail.
- The application connects as `finance_app`: not a superuser, no `BYPASSRLS`, not the table owner.
  Call `set_current_user(session, user_id)` (`app/db/session.py`); it applies the setting to every
  transaction of that session.
- `categories`: rows with `user_id IS NULL` are readable by everyone and writable by no one through
  the application.
- Foreign key checks ignore RLS. Composite keys tie `import_jobs` and `transactions` to an account
  (and import job) of the same user; a trigger restricts `category_id` and `parent_id` to the
  user's own or system categories.
- `audit_events` grants only `SELECT` and `INSERT`. Rows are removed only when the user is deleted.
- `users.role` cannot be written by the application.
- Login has to find a user by email before a user is set. The `SECURITY DEFINER` function
  `find_login(email)` returns only the id and password hash for one exact email. It runs as the
  migration owner, which must be able to bypass RLS; check this when choosing a managed database.

## 6. Planned before production

- `merchants` — canonical merchant identity and aliases.
- `recurring_transactions` — detected subscriptions and recurring payments.
- `account_consents` — data-source permissions, consent status, revocation.
