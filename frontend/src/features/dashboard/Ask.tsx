"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

import { button, card, quietButton } from "@/components/ui";
import { api, ApiError, type ChatMessage } from "@/lib/api";
import { financialYearLabel, monthLabel } from "@/lib/format";

const EXAMPLES = [
  "How much of my salary was left over last month?",
  "Where did most of my money go this financial year?",
  "Compare my spending in October and November.",
  "Which month did I save the most?",
];

const TOOL_NAMES: Record<string, string> = {
  get_overview: "Salary and spending summary",
  get_spending_by_category: "Spending by category",
  get_monthly_history: "Month by month history",
  find_transactions: "Transaction search",
  compare_periods: "Comparison of two periods",
  get_upcoming_salary: "Expected salary",
  get_bank_balance: "Bank balance",
};

/** A short description of what a tool call looked at, from its inputs. */
function describe(tool: string, input: Record<string, unknown>): string {
  const label = TOOL_NAMES[tool] ?? tool;
  const parts: string[] = [];
  const month = (value: unknown) => (typeof value === "string" ? monthLabel(value) : null);
  const year = (value: unknown) => (typeof value === "number" ? financialYearLabel(value) : null);
  for (const key of ["month", "month_a", "month_b"]) parts.push(month(input[key]) ?? "");
  for (const key of ["financial_year", "financial_year_a", "financial_year_b"]) {
    parts.push(year(input[key]) ?? "");
  }
  for (const key of ["search", "category_name"]) {
    if (typeof input[key] === "string") parts.push(`“${input[key]}”`);
  }
  const shown = parts.filter(Boolean).join(", ");
  return shown ? `${label}: ${shown}` : label;
}

function Sources({ message }: { message: ChatMessage }) {
  if (!message.sources || message.sources.length === 0) return null;
  return (
    <details className="mt-3 text-xs text-muted">
      <summary className="cursor-pointer">Based on {message.sources.length} lookup(s) in your records</summary>
      <ul className="mt-1 list-disc pl-5">
        {message.sources.map((source, index) => (
          <li key={index}>{describe(source.tool, source.input)}</li>
        ))}
      </ul>
    </details>
  );
}

export function Ask() {
  const [messages, setMessages] = useState<ChatMessage[] | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api
      .chat()
      .then(setMessages)
      .catch((caught) => setError(caught instanceof Error ? caught.message : "Something went wrong"));
  }, []);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages?.length, busy]);

  async function send(question: string) {
    const asked = question.trim();
    if (!asked || busy) return;
    setBusy(true);
    setError("");
    try {
      const added = await api.ask(asked);
      setMessages((current) => [...(current ?? []), ...added]);
      setText("");
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) {
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/login");
        return;
      }
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(text);
  }

  function onKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send(text);
    }
  }

  async function clear() {
    if (!window.confirm("Delete this whole conversation?")) return;
    try {
      await api.clearChat();
      setMessages([]);
      setError("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-extrabold tracking-tight">Ask</h1>
          <p className="text-sm text-muted">Questions about your salary, spending and savings.</p>
        </div>
        {messages && messages.length > 0 && (
          <button type="button" className={quietButton} onClick={clear}>
            Clear conversation
          </button>
        )}
      </div>

      <section className={`${card} flex min-h-[28rem] flex-col`} aria-label="Conversation">
        <ul className="flex flex-1 flex-col gap-4" aria-live="polite">
          {messages === null && !error && <li className="text-sm text-muted">Loading…</li>}
          {messages?.length === 0 && (
            <li className="flex flex-col gap-3">
              <p className="text-sm text-muted">Try one of these, or ask your own:</p>
              <div className="flex flex-col gap-2">
                {EXAMPLES.map((example) => (
                  <button
                    key={example}
                    type="button"
                    className={`${quietButton} !h-auto !min-h-11 justify-start py-2 text-left`}
                    onClick={() => void send(example)}
                    disabled={busy}
                  >
                    {example}
                  </button>
                ))}
              </div>
            </li>
          )}
          {messages?.map((message) => (
            <li
              key={message.id}
              className={
                message.role === "user"
                  ? "ml-auto max-w-[85%] rounded-2xl bg-accent px-4 py-2.5 text-sm text-white"
                  : "max-w-[92%] rounded-2xl border border-line bg-background px-4 py-3 text-sm"
              }
            >
              <p className="whitespace-pre-wrap break-words">{message.content}</p>
              {message.role === "assistant" && (
                <>
                  {message.unverified && message.unverified.length > 0 && (
                    <p role="alert" className="mt-2 rounded-lg bg-accent-soft p-2 text-xs text-negative">
                      I could not match {message.unverified.map((a) => `₹${a}`).join(", ")} to your
                      records. Please check before relying on it.
                    </p>
                  )}
                  <Sources message={message} />
                </>
              )}
            </li>
          ))}
          {busy && (
            <li className="max-w-[92%] rounded-2xl border border-line bg-background px-4 py-3 text-sm text-muted">
              Looking at your records…
            </li>
          )}
        </ul>
        <div ref={end} />
        {error && (
          <p role="alert" className="mt-3 rounded-xl bg-accent-soft p-3 text-sm text-negative">
            {error}
          </p>
        )}
        <form onSubmit={submit} className="mt-4 flex items-end gap-2 border-t border-line pt-4">
          <textarea
            aria-label="Your question"
            rows={2}
            maxLength={1000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKey}
            placeholder="Ask about your money"
            className="min-h-11 flex-1 resize-none rounded-xl border border-line bg-surface px-3 py-2 text-sm"
          />
          <button className={button} disabled={busy || text.trim() === ""}>
            {busy ? "Asking…" : "Ask"}
          </button>
        </form>
      </section>
      <p className="text-xs text-muted">
        To answer, your question and the matching figures and transaction descriptions are sent to
        Claude, made by Anthropic. Figures come from your records, not from the model&apos;s memory.
        Answers can still be wrong, so check anything important.
      </p>
    </>
  );
}
