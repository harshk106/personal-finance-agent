"use client";

import { card, heading, quietButton } from "@/components/ui";
import { api, type PayeeRule } from "@/lib/api";

export function Payees({
  payees,
  onChanged,
  onError,
}: {
  payees: PayeeRule[];
  onChanged: () => Promise<void>;
  onError: (error: unknown) => void;
}) {
  async function forget(id: string) {
    try {
      await api.forgetPayee(id);
      await onChanged();
    } catch (caught) {
      onError(caught);
    }
  }

  return (
    <section className={card} aria-labelledby="payees-title">
      <h2 id="payees-title" className={heading}>
        Remembered payees
      </h2>
      <p className="mt-1 text-sm text-muted">
        New transactions with these get the same category. Forgetting one leaves existing
        transactions as they are.
      </p>
      {payees.length === 0 ? (
        <p className="mt-2 text-sm text-muted">None yet.</p>
      ) : (
        <ul className="mt-2 max-h-72 divide-y divide-line overflow-y-auto text-sm">
          {payees.map((rule) => (
            <li key={rule.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span className="min-w-0 break-words">
                {rule.payee} <span className="text-muted">→ {rule.category_name}</span>
                {rule.direction === "CREDIT" && <span className="text-muted"> (money in)</span>}
              </span>
              <button
                type="button"
                className={quietButton}
                aria-label={`Forget ${rule.payee}`}
                onClick={() => forget(rule.id)}
              >
                Forget
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
