"use client";

import { useEffect, useState } from "react";

import { card, heading, linkButton } from "@/components/ui";
import { api, type CategoryTotal, type Period, type Summary, type Transaction } from "@/lib/api";
import { dayLabel, money, payeeTitle } from "@/lib/format";

import { Avatar } from "./Avatar";

const size = (value: string) => Math.max(Number(value), 0);
const TOP = 8;
const PREVIEW = 8;

/** The latest transactions behind one category's total. */
function Detail({
  period,
  category,
  onSeeAll,
}: {
  period: Period;
  category: string;
  onSeeAll: () => void;
}) {
  const [page, setPage] = useState<{ items: Transaction[]; total: number } | null>(null);
  const [error, setError] = useState("");
  // The period is a new object on every render, so the effect follows its contents.
  const wanted = JSON.stringify(period);

  useEffect(() => {
    let stale = false;
    api
      .transactions(JSON.parse(wanted) as Period, { view: "all", direction: "", category, search: "", limit: PREVIEW })
      .then((found) => {
        if (!stale) setPage(found);
      })
      .catch((caught) => {
        if (!stale) setError(caught instanceof Error ? caught.message : "Something went wrong");
      });
    return () => {
      stale = true;
    };
  }, [wanted, category]);

  if (error) return <p className="px-2 py-2 text-sm text-negative">{error}</p>;
  if (!page) return <p className="px-2 py-2 text-sm text-muted">Loading…</p>;
  return (
    <div className="mb-3 ml-12 border-l-2 border-line pl-3">
      <ul className="divide-y divide-line">
        {page.items.map((item) => (
          <li key={item.id} className="flex justify-between gap-3 py-2 text-sm">
            <span className="min-w-0 truncate" title={item.raw_description}>
              <span className="mr-2 text-xs text-muted">{dayLabel(item.transaction_date)}</span>
              {payeeTitle(item.raw_description)}
            </span>
            <span className="flex-none tabular-nums">
              {item.direction === "CREDIT" ? "+" : ""}
              {money(item.amount)}
            </span>
          </li>
        ))}
      </ul>
      <button type="button" className={`${linkButton} py-2 text-sm`} onClick={onSeeAll}>
        {page.total > PREVIEW ? `See all ${page.total} and` : "Open in Transactions to"} change
        categories
      </button>
    </div>
  );
}

export function SpendList({
  period,
  summary,
  totals,
  onOpen,
}: {
  period: Period;
  summary: Summary;
  totals: CategoryTotal[];
  onOpen: (category: string) => void;
}) {
  const [open, setOpen] = useState("");
  const [all, setAll] = useState(false);
  const largest = Math.max(1, ...totals.map((t) => size(t.amount)));
  const basis = summary.salary === null ? "of spending" : "of salary";

  return (
    <section className={`${card} min-w-0`} aria-labelledby="where-title">
      <h2 id="where-title" className={heading}>
        Where it was spent
      </h2>
      <p className="mt-0.5 text-sm text-muted">Select a category to see the payments in it.</p>
      {totals.length === 0 ? (
        <p className="py-8 text-center text-sm text-muted">No spending recorded in this period.</p>
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {(all ? totals : totals.slice(0, TOP)).map((total) => {
            const key = total.category_id ?? "none";
            return (
              <li key={key}>
                <button
                  type="button"
                  aria-expanded={open === key}
                  onClick={() => setOpen(open === key ? "" : key)}
                  className="flex w-full items-center gap-3 rounded-lg px-1 py-3 text-left hover:bg-background"
                >
                  <Avatar name={total.name} />
                  <span className="min-w-0 flex-1">
                    <span className="flex justify-between gap-3 text-sm">
                      <span className="truncate font-semibold">{total.name}</span>
                      <span className="font-semibold tabular-nums">{money(total.amount)}</span>
                    </span>
                    <span className="mt-1.5 flex items-center gap-3">
                      <span aria-hidden="true" className="h-1.5 flex-1 rounded-full bg-line">
                        <span
                          className="block h-full rounded-full"
                          style={{
                            width: `${(size(total.amount) / largest) * 100}%`,
                            background: "var(--series-spending)",
                          }}
                        />
                      </span>
                      <span className="w-24 flex-none text-right text-xs text-muted">
                        {total.share !== null &&
                          `${total.share === 0 && size(total.amount) > 0 ? "<1" : total.share}% ${basis}`}
                      </span>
                    </span>
                  </span>
                </button>
                {open === key && (
                  <Detail period={period} category={key} onSeeAll={() => onOpen(key)} />
                )}
              </li>
            );
          })}
        </ul>
      )}
      {totals.length > TOP && (
        <button type="button" className={`${linkButton} mt-3 text-sm`} onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${totals.length} categories`}
        </button>
      )}
    </section>
  );
}
