# Product Requirements Document — Personal Finance AI

**Version:** 1.0 (draft) · **Status:** Living document · **Source:** Product Blueprint v1.0

## 1. Product objective

Give users a single place to understand, track and manage their personal finances through
conversational AI and accurate financial analytics.

| | |
|---|---|
| Initial users | Friends and invited beta testers |
| Primary interface | Web application |
| Secondary interface | WhatsApp assistant (V1.1) |
| Data sources | File uploads (CSV, Excel, PDF); authorised integrations later |

**Non-negotiable principle:** the LLM never invents financial figures. Every numerical answer must
be traceable to the underlying transaction records and computed by deterministic code.

## 2. Problems we solve

| User problem | Product capability |
|---|---|
| I don't know where my money goes | Expense tracking and categorisation |
| I don't know how much I can save | Income and cash-flow analysis |
| I forget recurring payments | Subscription and bill tracking |
| I cannot understand my spending patterns | Financial insights and anomaly detection |
| I have to manually analyse transactions | Conversational financial assistant |

### Reference user journey

1. A beta user signs up and uploads a bank statement and a credit card statement.
2. The system imports, de-duplicates and categorises transactions into a financial profile.
3. The user asks "How much did I spend in November?" and receives a SQL-derived total with a
   category breakdown.
4. The user follows up with "Why did I spend more this month?" and gets a comparison against the
   previous month, with an offer to list the contributing transactions.

## 3. User roles

| Role | Permissions |
|---|---|
| User | Access and manage only their own financial data |
| Admin | Manage users, system health and support (no casual access to user financial data) |
| System | Process uploads, categorise transactions, generate insights |

Each user's statements, transactions, conversations and summaries are strictly isolated.

## 4. Functional modules

1. **Financial Dashboard** — income and expenses, monthly savings, cash flow, account balances,
   monthly trends; net worth once assets and liabilities exist.
2. **Account and Transaction Management** — multiple bank and credit card accounts, transaction
   history, income/expense classification, own-account transfers, duplicate detection.
3. **Expense Management** — automatic categorisation, custom categories, monthly budgets,
   merchant-level spending, trends, recurring expenses.
4. **Financial Data Ingestion** — CSV, Excel, PDF bank and card statements, import validation and
   error reporting; Account Aggregator integration later.
5. **AI Finance Assistant** — natural-language questions, spending analysis, monthly summaries,
   period comparisons, transaction explanations, follow-ups with conversation context.
6. **Proactive Insights** — budget threshold alerts, unusual transactions, spending increases,
   upcoming recurring payments, monthly reports.
7. **WhatsApp Assistant** — same agent and financial profile as the web app, over WhatsApp.
8. **Security and Privacy** — authentication, user isolation, encryption, audit logs, consent
   management, data export and deletion.

## 5. MVP scope

| Feature | MVP | Later |
|---|---|---|
| User authentication | Yes | |
| CSV / Excel upload | Yes | |
| PDF statement upload | Yes | |
| Transaction categorisation | Yes | |
| Expense dashboard | Yes | |
| AI chat | Yes | |
| WhatsApp interface | | V1.1 |
| Budget tracking | Basic | Advanced |
| Subscription detection | | V1.1 |
| Account Aggregator integration | | V2 |
| Investment portfolio management | | V2 |
| Wealth management | | V2 |

WhatsApp is designed into the architecture from day one (shared backend, channel-agnostic
conversations) even though the integration ships after the web MVP.

## 6. Non-functional requirements

- **Accuracy:** 100% correct totals on the golden test set (see `EVALUATION.md`).
- **Isolation:** zero cross-user data access in security tests.
- **Idempotency:** re-importing the same statement creates zero duplicate transactions.
- **Privacy:** synthetic data in development; never request bank passwords, OTPs or PINs; never log
  full account numbers or statement contents; minimise data sent to the LLM.
- **Auditability:** imports, edits and important agent actions are recorded in audit events.
- **User control:** users can export and delete their account and data.

## 7. Out of scope for v1

Wealth management, research analyst, goal planner, quantitative research and trading. These are
later modules that reuse this platform's data, auth, calculations and evaluation framework.

## 8. Beta release criteria

See `EVALUATION.md` §4. The product is not "done" merely because it answers questions.

## 9. Open questions

- LLM provider for v1 (Amazon Bedrock vs. another provider).
- ~~Authentication approach~~ Decided 2026-12-04: self-managed email and password.
- Supported banks and statement formats for the first beta cohort.
- Employer outside-work / IP policy check before any commercialisation.
