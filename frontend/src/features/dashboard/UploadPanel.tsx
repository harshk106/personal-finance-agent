"use client";

import { useState, type FormEvent } from "react";

import { button, card, input, label, quietButton } from "@/components/ui";
import { api, type Account, type ImportResult } from "@/lib/api";

const TYPES = [
  ["SAVINGS", "Savings account"],
  ["CURRENT", "Current account"],
  ["CREDIT_CARD", "Credit card"],
  ["WALLET", "Wallet"],
  ["CASH", "Cash"],
];

const message = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong";

export function UploadPanel({
  accounts,
  onChanged,
}: {
  accounts: Account[];
  onChanged: () => Promise<void>;
}) {
  const [adding, setAdding] = useState(false);
  const [chosen, setChosen] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);
  const showAccountForm = adding || accounts.length === 0;
  const accountId = chosen || accounts[0]?.id || "";

  async function run(event: FormEvent<HTMLFormElement>, action: (data: FormData) => Promise<void>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      await action(new FormData(form));
      form.reset();
      await onChanged();
    } catch (caught) {
      setError(message(caught));
    } finally {
      setBusy(false);
    }
  }

  const addAccount = (data: FormData) =>
    api
      .createAccount(String(data.get("name")), String(data.get("type")), String(data.get("last4")))
      .then((account) => {
        setChosen(account.id);
        setAdding(false);
      });

  const upload = async (data: FormData) => {
    setResult(await api.upload(accountId, data.get("file") as File));
  };

  return (
    <section className={card} aria-labelledby="upload-title">
      <h2 id="upload-title" className="font-medium">
        Upload account statement
      </h2>
      {showAccountForm ? (
        <form onSubmit={(e) => run(e, addAccount)} className="mt-3 grid gap-3 sm:grid-cols-4">
          <label className={label}>
            Account name
            <input name="name" required maxLength={50} placeholder="Salary account" className={input} />
          </label>
          <label className={label}>
            Type
            <select name="type" className={input}>
              {TYPES.map(([value, text]) => (
                <option key={value} value={value}>
                  {text}
                </option>
              ))}
            </select>
          </label>
          <label className={label}>
            Last 4 digits (optional)
            <input name="last4" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} className={input} />
          </label>
          <div className="flex items-end gap-2">
            <button className={button} disabled={busy}>
              Add account
            </button>
            {accounts.length > 0 && (
              <button type="button" className={quietButton} onClick={() => setAdding(false)}>
                Cancel
              </button>
            )}
          </div>
        </form>
      ) : (
        <form onSubmit={(e) => run(e, upload)} className="mt-3 flex flex-wrap items-end gap-3">
          <label className={label}>
            Account
            <select value={accountId} onChange={(e) => setChosen(e.target.value)} className={input}>
              {accounts.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.account_name}
                  {account.account_number_last4 && ` ··${account.account_number_last4}`}
                </option>
              ))}
            </select>
          </label>
          <label className={label}>
            Statement file (.csv or .xlsx, up to 5 MB)
            <input name="file" type="file" required accept=".csv,.xlsx" className={input} />
          </label>
          <button className={button} disabled={busy}>
            {busy ? "Importing…" : "Upload"}
          </button>
          <button type="button" className={quietButton} onClick={() => setAdding(true)}>
            Add another account
          </button>
        </form>
      )}
      <p className="mt-3 text-sm text-foreground/60">
        Try it with the{" "}
        <a href="/sample-statement.csv" download className="underline">
          made-up sample statement
        </a>
        . Your file is read once and not stored.
      </p>
      {error && (
        <p role="alert" className="mt-3 text-sm text-rose-600">
          {error}
        </p>
      )}
      {result && (
        <div role="status" className="mt-3 text-sm">
          <p>
            Imported {result.successful_rows} new, skipped {result.duplicate_rows} already imported,
            could not read {result.failed_rows}.
          </p>
          {result.error_report && (
            <ul className="mt-1 text-rose-600">
              {result.error_report.rows.slice(0, 10).map((row) => (
                <li key={row.row}>
                  Row {row.row}: {row.reason}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
