"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { button, input, label, pill, quietButton } from "@/components/ui";
import { api, type ImportResult, type StatementSource } from "@/lib/api";

const SOURCES: [StatementSource, string][] = [
  ["BANK", "Bank account"],
  ["CREDIT_CARD", "Credit card"],
];

export function UploadDialog({
  onClose,
  onImported,
}: {
  onClose: () => void;
  onImported: () => Promise<void>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [source, setSource] = useState<StatementSource>("BANK");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);

  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await api.upload(source, new FormData(form).get("file") as File));
      form.reset();
      await onImported();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      aria-labelledby="upload-title"
      className="m-auto w-[min(30rem,calc(100%-2rem))] rounded-2xl border border-line bg-surface p-6 text-foreground backdrop:bg-black/50"
    >
      <div className="flex items-center justify-between gap-4">
        <h2 id="upload-title" className="font-display text-xl font-extrabold">
          Upload statement
        </h2>
        <button type="button" aria-label="Close" className={quietButton} onClick={onClose}>
          ✕
        </button>
      </div>
      <form onSubmit={upload} className="mt-4 flex flex-col gap-4">
        <label className={`${label} rounded-xl border-2 border-dashed border-line p-5`}>
          <span className="font-semibold text-foreground">CSV or Excel (.xlsx, .xls) file, up to 5 MB</span>
          One month, a full year or everything to date. Dates are read from the file.
          <input
            name="file"
            type="file"
            required
            accept=".csv,.xlsx,.xls"
            className={`${input} mt-2 py-2`}
          />
        </label>
        <div role="group" aria-label="This statement is from">
          <p className="mb-2 text-sm font-semibold">This statement is from</p>
          <div className="grid grid-cols-2 gap-2">
            {SOURCES.map(([value, text]) => (
              <button
                key={value}
                type="button"
                aria-pressed={source === value}
                onClick={() => setSource(value)}
                className={pill}
              >
                {text}
              </button>
            ))}
          </div>
        </div>
        <p className="text-sm text-muted">
          Overlapping statements are not counted twice. Your file is read once and not stored. Try
          the{" "}
          <a href="/sample-statement.csv" download className="underline">
            made-up sample statement
          </a>
          .
        </p>
        <button className={button} disabled={busy}>
          {busy ? "Importing…" : "Import"}
        </button>
      </form>
      {error && (
        <p role="alert" className="mt-3 text-sm text-negative">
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
            <ul className="mt-1 text-negative">
              {result.error_report.rows.slice(0, 10).map((row) => (
                <li key={row.row}>
                  Row {row.row}: {row.reason}
                </li>
              ))}
            </ul>
          )}
          <button type="button" className={`${quietButton} mt-3`} onClick={onClose}>
            Done
          </button>
        </div>
      )}
    </dialog>
  );
}
