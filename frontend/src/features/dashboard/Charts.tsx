"use client";

import { useEffect, useRef, useState } from "react";

import { card, heading } from "@/components/ui";
import type { MonthTotals } from "@/lib/api";
import { money, monthLabel } from "@/lib/format";

// Numbers are used only for bar lengths. Every figure shown comes from the backend's string.
const size = (value: string | null | undefined) => Math.max(Number(value ?? 0), 0);

const SERIES = [
  { key: "salary", name: "Salary", color: "var(--series-income)" },
  { key: "expense", name: "Spending", color: "var(--series-spending)" },
  { key: "invested", name: "Invested", color: "var(--series-invested)" },
] as const;

const describe = (month: string, totals: MonthTotals | undefined) =>
  totals
    ? `${monthLabel(month)}: salary ${totals.salary === null ? "not found" : money(totals.salary)}, spending ${money(totals.expense)}, invested ${money(totals.invested)}`
    : `${monthLabel(month)}: no data`;

export function MonthlyChart({
  shown,
  months,
  selected,
  onSelect,
}: {
  /** The months along the axis, which may include some without data. */
  shown: string[];
  months: MonthTotals[];
  selected: string;
  onSelect: (month: string) => void;
}) {
  const [hovered, setHovered] = useState("");
  const byMonth = new Map(months.map((m) => [m.month, m]));
  const largest = Math.max(
    1,
    ...shown.flatMap((month) => SERIES.map((series) => size(byMonth.get(month)?.[series.key]))),
  );
  const focus = hovered || selected;
  const strip = useRef<HTMLDivElement>(null);

  // On a narrow screen the months scroll sideways, so bring the selected (or latest) one into view.
  const target = selected || months.at(-1)?.month;
  useEffect(() => {
    const box = strip.current;
    const bar = box?.querySelector<HTMLElement>(`[data-month="${target}"]`);
    if (box && bar) {
      const offset = bar.getBoundingClientRect().left - box.getBoundingClientRect().left;
      box.scrollLeft += offset - (box.clientWidth - bar.clientWidth) / 2;
    }
  }, [target, shown.length]);

  return (
    <section className={`${card} flex min-w-0 flex-col gap-3`} aria-labelledby="monthly-title">
      <div className="flex flex-wrap justify-between gap-2">
        <h2 id="monthly-title" className={heading}>
          Month by month
        </h2>
        <ul className="flex flex-wrap gap-3 text-sm text-muted">
          {SERIES.map((series) => (
            <li key={series.key} className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ background: series.color }} />
              {series.name}
            </li>
          ))}
        </ul>
      </div>
      <p className="min-h-10 text-sm text-muted" aria-live="polite">
        {focus ? describe(focus, byMonth.get(focus)) : "Select a month to see everything in it."}
      </p>
      <div ref={strip} className="flex flex-1 items-end gap-1 overflow-x-auto">
        {shown.map((month) => (
          <button
            key={month}
            data-month={month}
            type="button"
            disabled={!byMonth.has(month)}
            onClick={() => onSelect(month)}
            onMouseEnter={() => setHovered(month)}
            onMouseLeave={() => setHovered("")}
            onFocus={() => setHovered(month)}
            onBlur={() => setHovered("")}
            aria-pressed={month === selected}
            aria-label={describe(month, byMonth.get(month))}
            className="flex min-w-11 flex-1 flex-col items-center gap-2 rounded-lg px-0.5 py-2 aria-pressed:bg-accent-soft disabled:opacity-60"
          >
            <span className="flex h-56 items-end gap-0.5 border-b border-line">
              {SERIES.map((series) => (
                <span
                  key={series.key}
                  className="w-2.5 rounded-t"
                  style={{
                    height: `${(size(byMonth.get(month)?.[series.key]) / largest) * 100}%`,
                    background: series.color,
                  }}
                />
              ))}
            </span>
            <span className="text-xs text-muted">
              {shown.length > 12 ? monthLabel(month) : monthLabel(month).slice(0, 3)}
            </span>
          </button>
        ))}
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer text-muted">Show as table</summary>
        <div className="overflow-x-auto">
          <table className="mt-2 w-full min-w-96 text-right tabular-nums">
            <thead className="text-muted">
              <tr>
                <th className="text-left font-normal">Month</th>
                {SERIES.map((series) => (
                  <th key={series.key} className="font-normal">
                    {series.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.flatMap((month) => {
                const totals = byMonth.get(month);
                return totals ? (
                  <tr key={month}>
                    <td className="text-left">{monthLabel(month)}</td>
                    {SERIES.map((series) => (
                      <td key={series.key}>{money(totals[series.key] ?? "0")}</td>
                    ))}
                  </tr>
                ) : (
                  []
                );
              })}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
