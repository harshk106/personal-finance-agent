# Database Schema — Personal Finance AI

**Status:** Design (not yet migrated) · **Engine:** PostgreSQL 16 · **Migrations:** Alembic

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

RLS is a second safeguard behind application authorisation.

```sql
ALTER TABLE transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE transactions FORCE ROW LEVEL SECURITY;
CREATE POLICY user_isolation ON transactions
  USING (user_id = current_setting('app.current_user_id')::uuid);
```

The backend sets `SET LOCAL app.current_user_id = '<uuid>'` at the start of each request
transaction. The application connects as a non-superuser role without `BYPASSRLS`.

## 6. Planned before production

- `merchants` — canonical merchant identity and aliases.
- `recurring_transactions` — detected subscriptions and recurring payments.
- `account_consents` — data-source permissions, consent status, revocation.
