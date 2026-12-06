import { heading, input, pill, quietButton } from "@/components/ui";
import type { Category, Direction, Summary, Transaction, TransactionQuery, View } from "@/lib/api";
import { dayLabel, money, payeeTitle } from "@/lib/format";

import { Avatar } from "./Avatar";

const VIEWS: [View, string][] = [
  ["all", "Everything"],
  ["uncategorised", "Needs category"],
  ["card", "Credit card"],
  ["investments", "Investments"],
  ["income", "Income"],
  ["added", "Added by you"],
];

const DIRECTIONS: [Direction, string][] = [
  ["", "Debit and credit"],
  ["DEBIT", "Debit (money out)"],
  ["CREDIT", "Credit (money in)"],
];

const GROUPS = [
  ["EXPENSE", "Spending"],
  ["INCOME", "Income"],
  ["TRANSFER", "Transfers"],
] as const;

const tag = "rounded-md px-2 py-0.5 text-xs";

function ViewSummary({ view, summary }: { view: View; summary: Summary }) {
  const cards: Partial<Record<View, [string, string, string][]>> = {
    card: [
      ["Card purchases", summary.card_expense, "Counted in spending, less refunds"],
      ["Bills paid from bank", summary.card_bills_paid, "Not counted again as spending"],
    ],
    investments: [["Invested", summary.invested, "Money put in, less money taken out"]],
    income: [["Income", summary.income, "Money earned"]],
  };
  const shown = cards[view];
  if (!shown) return null;
  return (
    <dl className="grid gap-3 border-b border-line bg-background/60 p-5 sm:grid-cols-2 lg:grid-cols-3">
      {shown.map(([title, value, note]) => (
        <div key={title} className="rounded-xl border border-line bg-surface p-4">
          <dt className="text-sm font-semibold">{title}</dt>
          <dd className="mt-1 font-display text-xl font-bold tabular-nums">{money(value)}</dd>
          <dd className="mt-1 text-xs text-muted">{note}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Activity({
  summary,
  query,
  categoryName,
  list,
  categories,
  onQuery,
  onCategory,
  onDelete,
  remember,
  onRemember,
  saving,
  notice,
}: {
  summary: Summary;
  query: TransactionQuery;
  categoryName: string;
  /** Undefined while the first page for this selection is loading. */
  list: { items: Transaction[]; total: number } | undefined;
  categories: Category[];
  onQuery: (change: Partial<TransactionQuery>) => void;
  onCategory: (id: string, categoryId: string | null) => void;
  onDelete: (item: Transaction) => void;
  /** Whether a chosen category also applies to the same payee. */
  remember: boolean;
  onRemember: (value: boolean) => void;
  /** The change being saved, so the list shows it straight away. */
  saving: { id: string; categoryId: string } | null;
  notice: { text: string; failed: boolean } | null;
}) {
  return (
    <section
      className="overflow-hidden rounded-2xl border border-line bg-surface"
      aria-labelledby="activity-title"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 px-5 pt-5">
        <h2 id="activity-title" className={heading}>
          Transactions
        </h2>
        <div className="w-full sm:w-72">
          <input
            type="search"
            aria-label="Search transactions"
            placeholder="Search description or category"
            maxLength={100}
            value={query.search}
            onChange={(e) => onQuery({ search: e.target.value, limit: 50 })}
            className={input}
          />
        </div>
      </div>
      <div
        role="group"
        aria-label="Divide by"
        className="flex flex-wrap gap-2 border-b border-line p-5"
      >
        {VIEWS.map(([view, text]) => (
          <button
            key={view}
            type="button"
            aria-pressed={query.view === view}
            onClick={() => onQuery({ view, category: "", limit: 50 })}
            className={pill}
          >
            {text} <span className="ml-1 font-normal">{summary.counts[view]}</span>
          </button>
        ))}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-3">
        <div role="group" aria-label="Debit or credit" className="flex flex-wrap gap-2">
          {DIRECTIONS.map(([direction, text]) => (
            <button
              key={text}
              type="button"
              aria-pressed={query.direction === direction}
              onClick={() => onQuery({ direction, limit: 50 })}
              className={pill}
            >
              {text}
            </button>
          ))}
        </div>
        <p className="text-sm text-muted" aria-live="polite">
          {list && `${list.total} ${list.total === 1 ? "transaction" : "transactions"}`}
        </p>
      </div>
      <ViewSummary view={query.view} summary={summary} />
      <label className="flex items-start gap-2 border-b border-line px-5 py-3 text-sm">
        <input
          type="checkbox"
          checked={remember}
          onChange={(e) => onRemember(e.target.checked)}
          className="mt-1 h-4 w-4 accent-[var(--accent)]"
        />
        <span>
          Remember my choice for the same payee
          <span className="block text-xs text-muted">
            Also applies it to their other payments you have not set by hand, and to future uploads.
          </span>
        </span>
      </label>
      {notice && (
        <p
          role={notice.failed ? "alert" : "status"}
          className={`sticky top-0 z-10 border-b border-line bg-accent-soft px-5 py-3 text-sm ${notice.failed ? "text-negative" : ""}`}
        >
          {notice.text}
        </p>
      )}
      {query.category && (
        <div className="flex flex-wrap items-center gap-3 bg-accent-soft px-5 py-2 text-sm">
          <span>
            Category: <strong>{categoryName}</strong>
          </span>
          <button type="button" className={quietButton} onClick={() => onQuery({ category: "" })}>
            Clear
          </button>
        </div>
      )}
      {!list ? (
        <p className="p-8 text-center text-sm text-muted">Loading…</p>
      ) : list.items.length === 0 ? (
        <p className="p-8 text-center text-sm text-muted">Nothing here for this selection.</p>
      ) : (
        <ul className="divide-y divide-line">
          {list.items.map((item, index) => {
            const name = payeeTitle(item.raw_description);
            const date = item.transaction_date;
            return (
              <li key={item.id}>
                {date !== list.items[index - 1]?.transaction_date && (
                  <p className="border-b border-line bg-background px-5 py-1.5 text-xs font-semibold text-muted">
                    {dayLabel(date)} {date.slice(0, 4)}
                  </p>
                )}
                <div className="flex items-start gap-3 px-5 py-3 text-sm">
                  <Avatar name={name} />
                  <div className="min-w-0 flex-1">
                    <div className="flex justify-between gap-3">
                      <p className="min-w-0 break-words font-semibold">{name}</p>
                      <p
                        className={`flex-none font-semibold tabular-nums ${item.direction === "CREDIT" ? "text-positive" : ""}`}
                      >
                        {item.direction === "CREDIT" ? "+" : "−"}
                        {money(item.amount)}
                      </p>
                    </div>
                    {name !== item.raw_description && (
                      <p className="break-all text-xs text-muted">{item.raw_description}</p>
                    )}
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <select
                        aria-label={`Category for ${item.raw_description}`}
                        value={saving?.id === item.id ? saving.categoryId : (item.category_id ?? "")}
                        disabled={saving !== null}
                        onChange={(e) => onCategory(item.id, e.target.value || null)}
                        className={`min-h-9 max-w-full rounded-lg border px-2 text-xs font-semibold ${item.category_id ? "border-line bg-surface" : "border-dashed border-accent bg-accent-soft text-accent-text"}`}
                      >
                        <option value="">Choose category</option>
                        {GROUPS.filter(
                          ([type]) => type !== "INCOME" || item.direction === "CREDIT",
                        ).map(([type, title]) => (
                          <optgroup key={type} label={title}>
                            {categories
                              .filter((c) => c.category_type === type)
                              .map((c) => (
                                <option key={c.id} value={c.id}>
                                  {c.name}
                                </option>
                              ))}
                          </optgroup>
                        ))}
                      </select>
                      {saving?.id === item.id && <span className="text-xs text-muted">Saving…</span>}
                      {item.on_card && (
                        <span className={`${tag} bg-accent-soft text-accent-text`}>Credit card</span>
                      )}
                      {item.manual && (
                        <span className={`${tag} bg-accent-soft text-accent-text`}>
                          Added by you
                        </span>
                      )}
                      {item.paid_from_cash && (
                        <span className={`${tag} bg-background text-muted`}>
                          From withdrawn cash, not counted again
                        </span>
                      )}
                      {item.manual && (
                        <button
                          type="button"
                          className="min-h-9 rounded-lg px-2 text-xs font-semibold text-negative underline"
                          aria-label={`Delete ${item.raw_description}`}
                          onClick={() => onDelete(item)}
                        >
                          Delete
                        </button>
                      )}
                      {item.transaction_type === "REFUND" && (
                        <span className={`${tag} bg-background text-muted`}>Refund</span>
                      )}
                      {item.transaction_type === "TRANSFER" && (
                        <span className={`${tag} bg-background text-muted`}>
                          Transfer, not spending
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {list && list.items.length < list.total && (
        <div className="border-t border-line p-4 text-center text-sm text-muted">
          {list.items.length < 200 ? (
            <button
              type="button"
              className={quietButton}
              onClick={() => onQuery({ limit: Math.min(query.limit + 50, 200) })}
            >
              Show more
            </button>
          ) : (
            "Showing the latest 200. Search or pick a shorter period to see others."
          )}
        </div>
      )}
    </section>
  );
}
