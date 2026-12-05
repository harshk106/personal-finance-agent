"use client";

import { useState } from "react";

import { card } from "@/components/ui";
import type { CategoryTotal, MonthTotals } from "@/lib/api";
import { money, monthLabel } from "@/lib/format";

// Numbers are used only for bar lengths. Every figure shown comes from the backend's string.
const size = (value: string) => Math.max(Number(value), 0);

const SERIES = [
  { key: "income", name: "Income", color: "var(--series-income)" },
  { key: "expense", name: "Spending", color: "var(--series-spending)" },
] as const;

export function MonthlyChart({
  months,
  selected,
  onSelect,
}: {
  months: MonthTotals[];
  selected: string;
  onSelect: (month: string) => void;
}) {
  const [hovered, setHovered] = useState<string | null>(null);
  const largest = Math.max(1, ...months.flatMap((m) => [size(m.income), size(m.expense)]));
  const shown = months.find((m) => m.month === (hovered ?? selected));

  return (
    <section className={card} aria-labelledby="monthly-title">
      <h2 id="monthly-title" className="font-medium">
        Income and spending by month
      </h2>
      <ul className="mt-2 flex gap-4 text-sm text-foreground/70">
        {SERIES.map((series) => (
          <li key={series.key} className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: series.color }} />
            {series.name}
          </li>
        ))}
      </ul>
      <p className="mt-2 min-h-5 text-sm" aria-live="polite">
        {shown &&
          `${monthLabel(shown.month)}: income ${money(shown.income)}, spending ${money(shown.expense)}`}
      </p>
      <div className="mt-3 flex items-end gap-2 overflow-x-auto">
        {months.map((m) => (
          <button
            key={m.month}
            type="button"
            onClick={() => onSelect(m.month)}
            onMouseEnter={() => setHovered(m.month)}
            onMouseLeave={() => setHovered(null)}
            onFocus={() => setHovered(m.month)}
            onBlur={() => setHovered(null)}
            aria-pressed={m.month === selected}
            aria-label={`${monthLabel(m.month)}: income ${money(m.income)}, spending ${money(m.expense)}`}
            className="flex min-w-16 flex-1 flex-col items-center gap-2 rounded-lg p-1 aria-pressed:bg-foreground/5"
          >
            <span className="flex h-40 items-end gap-0.5 border-b border-foreground/20">
              {SERIES.map((series) => (
                <span
                  key={series.key}
                  className="w-4 rounded-t"
                  style={{
                    height: `${(size(m[series.key]) / largest) * 100}%`,
                    background: series.color,
                  }}
                />
              ))}
            </span>
            <span className="text-xs text-foreground/70">{monthLabel(m.month)}</span>
          </button>
        ))}
      </div>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-foreground/70">Show as table</summary>
        <div className="overflow-x-auto">
          <table className="mt-2 w-full text-right tabular-nums">
            <thead className="text-foreground/60">
              <tr>
                <th className="text-left font-normal">Month</th>
                <th className="font-normal">Income</th>
                <th className="font-normal">Spending</th>
                <th className="font-normal">Savings</th>
              </tr>
            </thead>
            <tbody>
              {months.map((m) => (
                <tr key={m.month}>
                  <td className="text-left">{monthLabel(m.month)}</td>
                  <td>{money(m.income)}</td>
                  <td>{money(m.expense)}</td>
                  <td>{money(m.savings)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}

export function CategoryChart({ totals, month }: { totals: CategoryTotal[]; month: string }) {
  const largest = Math.max(1, ...totals.map((t) => size(t.amount)));
  return (
    <section className={card} aria-labelledby="category-title">
      <h2 id="category-title" className="font-medium">
        Spending by category, {monthLabel(month)}
      </h2>
      {totals.length === 0 ? (
        <p className="mt-3 text-sm text-foreground/70">No spending recorded this month.</p>
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {totals.map((total) => (
            <li key={total.category_id ?? "none"} title={`${total.name}: ${money(total.amount)}`}>
              <div className="flex justify-between gap-4 text-sm">
                <span>{total.name}</span>
                <span className="tabular-nums">{money(total.amount)}</span>
              </div>
              <div className="mt-1 h-2">
                <div
                  className="h-2 rounded-r"
                  style={{
                    width: `${(size(total.amount) / largest) * 100}%`,
                    background: "var(--series-spending)",
                  }}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
