"use client";

import { useState, type FormEvent } from "react";

import { button, input, label, quietButton } from "@/components/ui";
import type { Profile, SalaryChange } from "@/lib/api";

/** The in-hand salary, how long it stays the same, and which month a payment counts for. */
export function SalarySettings({
  profile,
  onSave,
}: {
  profile: Profile;
  onSave: (change: SalaryChange) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await onSave({
        monthly_salary: String(data.get("amount")).trim() || null,
        same_until: String(data.get("until")) || null,
        pays_next_month: data.get("next") === "on",
      });
      setOpen(false);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  if (!open) {
    return (
      <button type="button" className={quietButton} onClick={() => setOpen(true)}>
        {profile.monthly_salary === null ? "Add salary" : "Salary settings"}
      </button>
    );
  }
  return (
    <form
      onSubmit={save}
      className="flex w-full flex-col gap-3 rounded-xl bg-surface p-4 text-foreground sm:w-96"
    >
      <label className={label}>
        Monthly in-hand salary (₹)
        <input
          name="amount"
          type="number"
          step="0.01"
          min="0.01"
          defaultValue={profile.monthly_salary ?? ""}
          autoFocus
          className={input}
        />
      </label>
      <label className={label}>
        Stays the same until (optional)
        <input
          name="until"
          type="month"
          defaultValue={profile.salary_until ?? ""}
          className={input}
        />
      </label>
      <label className="flex items-start gap-2 text-sm">
        <input
          name="next"
          type="checkbox"
          defaultChecked={profile.salary_next_month}
          className="mt-1 h-4 w-4 accent-[var(--accent)]"
        />
        <span>
          Paid at month end, for the next month
          <span className="block text-xs text-muted">
            Salary received from the 20th onwards counts for the following month.
          </span>
        </span>
      </label>
      <div className="flex gap-2">
        <button className={button} disabled={busy}>
          Save
        </button>
        <button type="button" className={quietButton} onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
      {error && (
        <p role="alert" className="text-sm text-negative">
          {error}
        </p>
      )}
    </form>
  );
}
