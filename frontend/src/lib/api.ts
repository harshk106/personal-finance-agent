export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type HealthResponse = {
  status: string;
  application: string;
  version: string;
};

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, { signal, cache: "no-store" });
  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`);
  }
  return response.json();
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    // The session is an HttpOnly cookie, so every call has to include credentials.
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check that the backend is running.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = body?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => `${item.loc.at(-1)}: ${item.msg}`).join(". ")
      : (detail ?? "Something went wrong");
    throw new ApiError(response.status, message);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

export type User = { id: string; email: string; full_name: string | null };
export type Account = {
  id: string;
  account_name: string;
  account_type: string;
};
export type CategoryType = "EXPENSE" | "INCOME" | "TRANSFER";
export type Category = {
  id: string;
  name: string;
  category_type: CategoryType;
  user_id: string | null;
};
export type ImportResult = {
  id: string;
  account_id: string;
  file_name: string;
  created_at: string;
  successful_rows: number;
  duplicate_rows: number;
  failed_rows: number;
  error_report: { rows: { row: number; reason: string }[] } | null;
};
// Money arrives as a decimal string. Totals are computed by the backend, never here.
export type Transaction = {
  id: string;
  transaction_date: string;
  amount: string;
  direction: "CREDIT" | "DEBIT";
  transaction_type: string;
  raw_description: string;
  category_id: string | null;
  on_card: boolean;
  manual: boolean;
  paid_from_cash: boolean;
};
export type SalarySource = "statement" | "entered" | "mixed";
export type MonthTotals = {
  month: string;
  income: string;
  expense: string;
  savings: string;
  invested: string;
  salary: string | null;
  salary_source: SalarySource | null;
  salary_paid_on: string | null;
  left: string | null;
};
export type View = "all" | "uncategorised" | "card" | "investments" | "income" | "added";
export type Summary = {
  income: string;
  expense: string;
  invested: string;
  card_expense: string;
  other_expense: string;
  card_bills_paid: string;
  cash_logged: string;
  months_with_data: number;
  counts: Record<View, number>;
  salary_received: string;
  other_income: string;
  monthly_salary: string | null;
  salary: string | null;
  salary_source: SalarySource | null;
  salary_paid_on: string | null;
  months_without_salary: number;
  saved: string | null;
  left: string | null;
  spent_share: number | null;
  invested_share: number | null;
  left_share: number | null;
};
export type Profile = {
  monthly_salary: string | null;
  bank_balance: string | null;
  bank_balance_on: string | null;
  bank_balance_from: "you" | "statement" | null;
  salary_next_month: boolean;
  /** `YYYY-MM`: the last month the entered salary applies to. */
  salary_until: string | null;
};
export type SalaryChange = {
  monthly_salary: string | null;
  same_until: string | null;
  pays_next_month: boolean;
};
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  /** What an answer was based on: the tool used and what it looked at. */
  sources: { tool: string; input: Record<string, unknown> }[] | null;
  /** Rupee amounts in the answer that no lookup in the records contained. */
  unverified: string[] | null;
  created_at: string;
};
export type PaidWith = "BANK" | "CARD" | "CASH";
export type NewExpense = {
  amount: string;
  what: string;
  spent_on: string;
  category_id: string | null;
  paid_with: PaidWith;
  from_withdrawn_cash: boolean;
};
type MatchSide = {
  id: string;
  transaction_date: string;
  amount: string;
  raw_description: string;
  category_name: string | null;
};
export type Match = { expense: MatchSide; statement: MatchSide };
export type Upcoming = { months: string[]; salary: string | null; total: string | null };
export type PayeeRule = { id: string; payee: string; direction: string; category_name: string };
export type SortGroup = {
  key: string;
  direction: "DEBIT" | "CREDIT";
  count: number;
  total: string;
  transaction_ids: string[];
  samples: string[];
};
export type SortGroups = { total_groups: number; total_transactions: number; groups: SortGroup[] };
export type SortSuggestion = { key: string; category_id: string; category: string };
export type FlowPart = {
  kind: "spending" | "invested" | "left" | "overspent";
  name: string;
  amount: string;
  share: number | null;
  category_id: string | null;
};
export type Flow = { salary: string | null; parts: FlowPart[] };
export type Categorised = { payee: string | null; also_updated: number };
export type Period =
  | { mode: "month"; month: string }
  | { mode: "fy"; year: number }
  | { mode: "all" };
export type StatementSource = "BANK" | "CREDIT_CARD";
export type Direction = "" | "DEBIT" | "CREDIT";
export type TransactionQuery = {
  view: View;
  direction: Direction;
  category: string;
  search: string;
  limit: number;
};
export type CategoryTotal = {
  category_id: string | null;
  name: string;
  amount: string;
  share: number | null;
};

function periodParams(period: Period): URLSearchParams {
  const params = new URLSearchParams();
  if (period.mode === "month") params.set("month", period.month);
  if (period.mode === "fy") params.set("fy", String(period.year));
  return params;
}

export const api = {
  me: () => request<User>("/auth/me"),
  register: (email: string, password: string, fullName: string, inviteCode: string) =>
    request<User>(
      "/auth/register",
      json("POST", {
        email,
        password,
        full_name: fullName || null,
        invite_code: inviteCode || null,
      }),
    ),
  logIn: (email: string, password: string) =>
    request<User>("/auth/login", json("POST", { email, password })),
  logOut: () => request<void>("/auth/logout", { method: "POST" }),
  accounts: () => request<Account[]>("/accounts"),
  categories: () => request<Category[]>("/categories"),
  createCategory: (name: string, type: CategoryType) =>
    request<Category>("/categories", json("POST", { name, category_type: type })),
  upload: (source: StatementSource, file: File) => {
    const form = new FormData();
    form.set("source", source);
    form.set("file", file);
    return request<ImportResult>("/imports", { method: "POST", body: form });
  },
  imports: () => request<ImportResult[]>("/imports"),
  undoImport: (id: string) => request<void>(`/imports/${id}`, { method: "DELETE" }),
  transactions: (period: Period, query: TransactionQuery) => {
    const params = periodParams(period);
    params.set("view", query.view);
    if (query.direction) params.set("direction", query.direction);
    params.set("limit", String(query.limit));
    if (query.category) params.set("category", query.category);
    if (query.search) params.set("q", query.search);
    return request<{ items: Transaction[]; total: number }>(`/transactions?${params}`);
  },
  setCategory: (id: string, categoryId: string | null, remember: boolean) =>
    request<Categorised>(
      `/transactions/${id}/category`,
      json("POST", { category_id: categoryId, remember }),
    ),
  profile: () => request<Profile>("/profile"),
  setSalary: (change: SalaryChange) =>
    request<Profile>("/profile/salary", json("POST", change)),
  upcoming: () => request<Upcoming>("/analytics/upcoming"),
  flow: (period: Period) => request<Flow>(`/analytics/flow?${periodParams(period)}`),
  sortGroups: (period: Period) => request<SortGroups>(`/sort/groups?${periodParams(period)}`),
  sortApply: (transactionIds: string[], categoryId: string) =>
    request<{ sorted: number }>(
      "/sort/apply",
      json("POST", { transaction_ids: transactionIds, category_id: categoryId }),
    ),
  sortSuggest: (period: Period) =>
    request<SortSuggestion[]>(`/sort/suggest?${periodParams(period)}`, { method: "POST" }),
  chat: () => request<ChatMessage[]>("/chat"),
  ask: (message: string) => request<ChatMessage[]>("/chat", json("POST", { message })),
  clearChat: () => request<void>("/chat", { method: "DELETE" }),
  addExpense: (expense: NewExpense) =>
    request<Transaction>("/expenses", json("POST", expense)),
  deleteExpense: (id: string) => request<void>(`/expenses/${id}`, { method: "DELETE" }),
  matches: () => request<Match[]>("/expenses/matches"),
  mergeExpense: (id: string, statementId: string) =>
    request<void>(`/expenses/${id}/merge`, json("POST", { statement_id: statementId })),
  expenseNotMatched: (id: string) =>
    request<void>(`/expenses/${id}/not-matched`, { method: "POST" }),
  setBalance: (amount: string | null) =>
    request<Profile>("/profile/balance", json("POST", { bank_balance: amount })),
  payees: () => request<PayeeRule[]>("/payees"),
  forgetPayee: (id: string) => request<void>(`/payees/${id}/forget`, { method: "POST" }),
  months: () => request<MonthTotals[]>("/analytics/months"),
  summary: (period: Period) => request<Summary>(`/analytics/summary?${periodParams(period)}`),
  categoryTotals: (period: Period) =>
    request<CategoryTotal[]>(`/analytics/categories?${periodParams(period)}`),
};
