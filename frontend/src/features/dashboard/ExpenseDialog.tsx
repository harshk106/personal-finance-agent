"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { button, input, label, pill, quietButton } from "@/components/ui";
import { api, type Category, type PaidWith } from "@/lib/api";
import { money } from "@/lib/format";

const PAID: [PaidWith, string][] = [
  ["BANK", "UPI or bank"],
  ["CARD", "Credit card"],
  ["CASH", "Cash"],
];

/** Today in the user's own time zone, as `YYYY-MM-DD`. */
function today(): string {
  const now = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function ExpenseDialog({
  categories,
  onClose,
  onAdded,
}: {
  categories: Category[];
  onClose: () => void;
  onAdded: () => Promise<void>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const form = useRef<HTMLFormElement>(null);
  const [paidWith, setPaidWith] = useState<PaidWith>("BANK");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [added, setAdded] = useState("");

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    setAdded("");
    try {
      const saved = await api.addExpense({
        amount: String(data.get("amount")),
        what: String(data.get("what")),
        spent_on: String(data.get("date")),
        category_id: String(data.get("category")) || null,
        paid_with: paidWith,
        from_withdrawn_cash: data.get("atm") === "on",
      });
      setAdded(`Added ${money(saved.amount)} for ${saved.raw_description}.`);
      // Ready for the next one: the date, category and way of paying usually repeat.
      const next = form.current;
      if (next) {
        (next.elements.namedItem("amount") as HTMLInputElement).value = "";
        (next.elements.namedItem("what") as HTMLInputElement).value = "";
        (next.elements.namedItem("amount") as HTMLInputElement).focus();
      }
      await onAdded();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  const spending = categories.filter((c) => c.category_type === "EXPENSE");
  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="expense-title"
      className="m-auto w-[min(30rem,calc(100%-2rem))] rounded-2xl border border-line bg-surface p-6 text-foreground backdrop:bg-black/50"
    >
      <div className="flex items-center justify-between gap-4">
        <h2 id="expense-title" className="font-display text-xl font-extrabold">
          Add expense
        </h2>
        <button type="button" aria-label="Close" className={quietButton} onClick={onClose}>
          ✕
        </button>
      </div>
      <form ref={form} onSubmit={add} className="mt-4 flex flex-col gap-4">
        <div className="grid grid-cols-2 gap-3">
          <label className={label}>
            Amount (₹)
            <input
              name="amount"
              type="number"
              inputMode="decimal"
              step="0.01"
              min="0.01"
              required
              autoFocus
              className={input}
            />
          </label>
          <label className={label}>
            Date
            <input
              name="date"
              type="date"
              required
              defaultValue={today()}
              className={input}
            />
          </label>
        </div>
        <label className={label}>
          What was it for
          <input
            name="what"
            required
            maxLength={200}
            placeholder="For example: auto to office"
            className={input}
          />
        </label>
        <label className={label}>
          Category
          <select name="category" defaultValue="" className={input}>
            <option value="">Suggest one for me</option>
            {spending.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <div role="group" aria-label="Paid with">
          <p className="mb-2 text-sm font-semibold">Paid with</p>
          <div className="grid grid-cols-3 gap-2">
            {PAID.map(([value, text]) => (
              <button
                key={value}
                type="button"
                aria-pressed={paidWith === value}
                onClick={() => setPaidWith(value)}
                className={pill}
              >
                {text}
              </button>
            ))}
          </div>
          {paidWith === "CASH" ? (
            <label className="mt-3 flex items-start gap-2 text-sm">
              <input
                name="atm"
                type="checkbox"
                defaultChecked
                className="mt-1 h-4 w-4 accent-[var(--accent)]"
              />
              <span>
                From cash I took out at an ATM
                <span className="block text-xs text-muted">
                  ATM withdrawals already count as spending, so this is listed but not added to
                  your totals again.
                </span>
              </span>
            </label>
          ) : (
            <p className="mt-2 text-xs text-muted">
              If this payment shows up in a statement later, you will be asked whether to merge
              them so it is counted once.
            </p>
          )}
        </div>
        <button className={button} disabled={busy}>
          {busy ? "Adding…" : "Add expense"}
        </button>
      </form>
      {error && (
        <p role="alert" className="mt-3 text-sm text-negative">
          {error}
        </p>
      )}
      {added && (
        <p role="status" className="mt-3 text-sm">
          {added}{" "}
          <button type="button" className={`${quietButton} ml-2`} onClick={onClose}>
            Done
          </button>
        </p>
      )}
    </dialog>
  );
}
