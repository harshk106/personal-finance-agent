"use client";

import { card, input, quietButton } from "@/components/ui";
import type { Category, Transaction } from "@/lib/api";
import { dayLabel, money, monthLabel } from "@/lib/format";

const GROUPS = [
  ["EXPENSE", "Spending"],
  ["INCOME", "Income"],
  ["TRANSFER", "Transfers (not counted)"],
] as const;

export function Transactions({
  month,
  items,
  total,
  categories,
  onCategory,
  onMore,
}: {
  month: string;
  items: Transaction[];
  total: number;
  categories: Category[];
  onCategory: (id: string, categoryId: string | null) => void;
  onMore: () => void;
}) {
  return (
    <section className={card} aria-labelledby="transactions-title">
      <h2 id="transactions-title" className="font-medium">
        Transactions, {monthLabel(month)} ({total})
      </h2>
      <ul className="mt-3 divide-y divide-foreground/10">
        {items.map((item) => (
          <li key={item.id} className="grid gap-2 py-3 text-sm sm:grid-cols-[4rem_1fr_14rem_9rem]">
            <span className="text-foreground/60">{dayLabel(item.transaction_date)}</span>
            <span className="min-w-0 break-words">{item.raw_description}</span>
            <select
              aria-label={`Category for ${item.raw_description}`}
              value={item.category_id ?? ""}
              onChange={(e) => onCategory(item.id, e.target.value || null)}
              className={input}
            >
              <option value="">Uncategorised</option>
              {GROUPS.filter(([type]) => type !== "INCOME" || item.direction === "CREDIT").map(
                ([type, title]) => (
                  <optgroup key={type} label={title}>
                    {categories
                      .filter((c) => c.category_type === type)
                      .map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name}
                        </option>
                      ))}
                  </optgroup>
                ),
              )}
            </select>
            <span className="tabular-nums sm:text-right">
              {item.direction === "CREDIT" ? "+" : "−"}
              {money(item.amount)}
              {(item.transaction_type === "REFUND" || item.transaction_type === "TRANSFER") && (
                <span className="block text-xs text-foreground/60">
                  {item.transaction_type === "REFUND" ? "Refund" : "Transfer"}
                </span>
              )}
            </span>
          </li>
        ))}
      </ul>
      {items.length < total && items.length < 200 && (
        <button type="button" onClick={onMore} className={quietButton}>
          Show more
        </button>
      )}
      {items.length === 200 && total > 200 && (
        <p className="text-sm text-foreground/60">Showing the latest 200.</p>
      )}
    </section>
  );
}
