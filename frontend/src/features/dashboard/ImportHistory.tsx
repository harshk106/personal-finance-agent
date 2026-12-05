"use client";

import { useState } from "react";

import { card, quietButton } from "@/components/ui";
import { api, type Account, type ImportResult } from "@/lib/api";

const uploadedAt = (value: string) =>
  new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

export function ImportHistory({
  imports,
  accounts,
  onUndone,
  onError,
}: {
  imports: ImportResult[];
  accounts: Account[];
  onUndone: () => Promise<void>;
  onError: (error: unknown) => void;
}) {
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");

  async function undo(job: ImportResult) {
    const question =
      `Undo the upload of ${job.file_name}? This deletes the ${job.successful_rows} ` +
      "transactions it added, including any category changes you made to them.";
    if (!window.confirm(question)) return;
    setBusy(job.id);
    setNotice("");
    try {
      await api.undoImport(job.id);
      await onUndone();
      setNotice(`Removed the upload of ${job.file_name}.`);
    } catch (caught) {
      onError(caught);
    } finally {
      setBusy("");
    }
  }

  if (imports.length === 0 && !notice) return null;

  return (
    <section className={card} aria-labelledby="uploads-title">
      <h2 id="uploads-title" className="font-medium">
        Recent uploads
      </h2>
      <ul className="mt-2 divide-y divide-black/10 text-sm dark:divide-white/15">
        {imports.map((job) => (
          <li key={job.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <div className="min-w-0">
              <p className="break-words">{job.file_name}</p>
              <p className="text-foreground/60">
                {accounts.find((account) => account.id === job.account_id)?.account_name} ·{" "}
                {uploadedAt(job.created_at)} · {job.successful_rows} added
              </p>
            </div>
            <button
              type="button"
              className={quietButton}
              disabled={busy !== ""}
              aria-label={`Undo upload of ${job.file_name}`}
              onClick={() => undo(job)}
            >
              {busy === job.id ? "Undoing…" : "Undo"}
            </button>
          </li>
        ))}
      </ul>
      {notice && (
        <p role="status" className="mt-2 text-sm">
          {notice}
        </p>
      )}
    </section>
  );
}
