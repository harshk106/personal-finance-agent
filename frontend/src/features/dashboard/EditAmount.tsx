"use client";

import { useState, type FormEvent } from "react";

import { button, input, quietButton } from "@/components/ui";

/** A button that turns into a one-field form for an amount of money. */
export function EditAmount({
  name,
  current,
  min,
  onSave,
}: {
  name: string;
  current: string | null;
  min?: string;
  onSave: (amount: string | null) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = String(new FormData(event.currentTarget).get("amount")).trim();
    setBusy(true);
    setError("");
    try {
      await onSave(value === "" ? null : value);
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
        {current === null ? `Add ${name}` : `Edit ${name}`}
      </button>
    );
  }
  return (
    <form onSubmit={save} className="flex flex-wrap items-center gap-2 rounded-xl bg-surface p-2">
      <input
        name="amount"
        type="number"
        step="0.01"
        min={min}
        defaultValue={current ?? ""}
        aria-label={`Amount for ${name} in rupees`}
        autoFocus
        className={`${input} !w-40`}
      />
      <button className={button} disabled={busy}>
        Save
      </button>
      <button type="button" className={quietButton} onClick={() => setOpen(false)}>
        Cancel
      </button>
      {error && (
        <p role="alert" className="w-full text-sm text-negative">
          {error}
        </p>
      )}
    </form>
  );
}
