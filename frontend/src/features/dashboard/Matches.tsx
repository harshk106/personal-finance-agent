"use client";

import { useState } from "react";

import { card, quietButton } from "@/components/ui";
import { api, type Match } from "@/lib/api";
import { dayLabel, money, payeeTitle } from "@/lib/format";

/** Hand-added expenses that look like a payment in an uploaded statement. */
export function Matches({
  matches,
  onChanged,
  onError,
}: {
  matches: Match[];
  onChanged: () => Promise<void>;
  onError: (error: unknown) => void;
}) {
  const [busy, setBusy] = useState("");

  async function act(id: string, run: () => Promise<void>) {
    setBusy(id);
    try {
      await run();
      await onChanged();
    } catch (caught) {
      onError(caught);
    } finally {
      setBusy("");
    }
  }

  if (matches.length === 0) return null;
  return (
    <section className={`${card} !border-accent !bg-accent-soft`} aria-labelledby="matches-title">
      <h2 id="matches-title" className="font-display font-bold">
        {matches.length === 1
          ? "An expense you added looks like a payment in your statement"
          : `${matches.length} expenses you added look like payments in your statement`}
      </h2>
      <p className="mt-1 text-sm text-muted">
        Merge them so each is counted once. The statement row keeps your category and note.
      </p>
      <ul className="mt-3 flex flex-col gap-3">
        {matches.map(({ expense, statement }) => (
          <li key={expense.id} className="rounded-xl bg-surface p-4 text-sm">
            <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
              <p>
                <span className="text-muted">You added · {dayLabel(expense.transaction_date)}</span>
                <br />
                <strong>{expense.raw_description}</strong>
              </p>
              <p className="sm:text-right">
                <span className="text-muted">
                  Statement · {dayLabel(statement.transaction_date)}
                </span>
                <br />
                <strong>{payeeTitle(statement.raw_description)}</strong>
              </p>
            </div>
            <p className="mt-2 font-semibold tabular-nums">{money(expense.amount)}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button
                type="button"
                className={quietButton}
                disabled={busy !== ""}
                aria-label={`Merge ${expense.raw_description}`}
                onClick={() => act(expense.id, () => api.mergeExpense(expense.id, statement.id))}
              >
                {busy === expense.id ? "Working…" : "Merge"}
              </button>
              <button
                type="button"
                className={quietButton}
                disabled={busy !== ""}
                aria-label={`Not the same: ${expense.raw_description}`}
                onClick={() => act(expense.id, () => api.expenseNotMatched(expense.id))}
              >
                Not the same
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
