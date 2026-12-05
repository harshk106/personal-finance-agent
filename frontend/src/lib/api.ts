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
  account_number_last4: string | null;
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
};
export type MonthTotals = { month: string; income: string; expense: string; savings: string };
export type CategoryTotal = { category_id: string | null; name: string; amount: string };

export const api = {
  me: () => request<User>("/auth/me"),
  register: (email: string, password: string, fullName: string) =>
    request<User>(
      "/auth/register",
      json("POST", { email, password, full_name: fullName || null }),
    ),
  logIn: (email: string, password: string) =>
    request<User>("/auth/login", json("POST", { email, password })),
  logOut: () => request<void>("/auth/logout", { method: "POST" }),
  accounts: () => request<Account[]>("/accounts"),
  createAccount: (name: string, type: string, last4: string) =>
    request<Account>(
      "/accounts",
      json("POST", {
        account_name: name,
        account_type: type,
        account_number_last4: last4 || null,
      }),
    ),
  categories: () => request<Category[]>("/categories"),
  createCategory: (name: string, type: CategoryType) =>
    request<Category>("/categories", json("POST", { name, category_type: type })),
  upload: (accountId: string, file: File) => {
    const form = new FormData();
    form.set("account_id", accountId);
    form.set("file", file);
    return request<ImportResult>("/imports", { method: "POST", body: form });
  },
  imports: () => request<ImportResult[]>("/imports"),
  undoImport: (id: string) => request<void>(`/imports/${id}`, { method: "DELETE" }),
  transactions: (month: string, limit: number) =>
    request<{ items: Transaction[]; total: number }>(
      `/transactions?month=${month}&limit=${limit}`,
    ),
  setCategory: (id: string, categoryId: string | null) =>
    request<Transaction>(`/transactions/${id}`, json("PATCH", { category_id: categoryId })),
  months: () => request<MonthTotals[]>("/analytics/months"),
  categoryTotals: (month: string) =>
    request<CategoryTotal[]>(`/analytics/categories?month=${month}`),
};
