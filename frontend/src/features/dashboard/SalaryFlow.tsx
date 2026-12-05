"use client";

import { card, linkButton } from "@/components/ui";
import type { Period, Profile, SalaryChange, Summary } from "@/lib/api";
import { dayLabel, money } from "@/lib/format";

import { SalarySettings } from "./SalarySettings";

const figure = "font-display font-extrabold tabular-nums tracking-tight";
// Numbers are used only for bar lengths. Every figure shown comes from the backend's string.
const size = (value: string | null | undefined) => Math.max(Number(value ?? 0), 0);

function sourceNote(summary: Summary | null, mode: Period["mode"]): string {
  if (!summary || summary.salary === null) return "Your monthly in-hand salary";
  if (summary.salary_source === "statement") {
    const paid = summary.salary_paid_on;
    return paid
      ? `Credited on ${dayLabel(paid)} ${paid.slice(0, 4)}, as shown in your statement`
      : "Received, as shown in your statements";
  }
  if (summary.salary_source === "entered") {
    return mode === "month"
      ? "The salary you entered. None was found in this month's statement."
      : "Based on the salary you entered";
  }
  return "From your statements, with your entered salary for months that show none";
}

function Part({
  name,
  amount,
  share,
  color,
  note,
  testId,
  negative,
}: {
  name: string;
  amount: string | null;
  share: number | null;
  color: string;
  note: string;
  testId: string;
  negative?: boolean;
}) {
  return (
    <div className="rounded-xl border border-line p-4">
      <dt className="flex items-center gap-2 text-sm font-medium text-muted">
        <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
        {name}
      </dt>
      <dd
        className={`${figure} mt-2 text-2xl ${negative ? "text-negative" : ""}`}
        data-testid={`total-${testId}`}
      >
        {amount === null ? "—" : money(amount)}
      </dd>
      <dd className="mt-1 text-xs text-muted">
        {share !== null && <strong className="text-foreground">{share}% of salary · </strong>}
        {note}
      </dd>
    </div>
  );
}

/** Salary in, and what became of it. */
export function SalaryFlow({
  mode,
  title,
  summary,
  profile,
  onSalary,
  onMoneyIn,
}: {
  mode: Period["mode"];
  title: string;
  /** Null before any statement has been uploaded. */
  summary: Summary | null;
  profile: Profile;
  onSalary: (change: SalaryChange) => Promise<void>;
  onMoneyIn: () => void;
}) {
  const salary = summary ? summary.salary : profile.monthly_salary;
  const left = summary?.left ?? null;
  const saved = summary?.saved ?? null;
  const overspent = left?.startsWith("-") ?? false;
  const bar: [string, number][] = [
    ["var(--series-spending)", size(summary?.expense)],
    ["var(--series-invested)", size(summary?.invested)],
    ["var(--series-income)", size(left)],
  ];
  const whole = Math.max(size(salary), size(summary?.expense) + size(summary?.invested), 1);

  return (
    <section className={`${card} overflow-hidden !p-0`} aria-labelledby="salary-title">
      <div className="flex flex-wrap items-start justify-between gap-4 bg-hero p-6 text-white">
        <div className="min-w-0">
          <h2 id="salary-title" className="text-sm font-medium text-white/80">
            {mode === "month" ? `Salary for ${title}` : `Salary, ${title}`}
          </h2>
          <p className={`${figure} mt-1 text-4xl sm:text-5xl`} data-testid="total-Salary">
            {salary === null ? "Not found" : money(salary)}
          </p>
          <p className="mt-2 text-sm text-white/80">{sourceNote(summary, mode)}</p>
        </div>
        <div className="max-w-full text-foreground">
          <SalarySettings profile={profile} onSave={onSalary} />
        </div>
      </div>
      {summary && (
        <div className="p-5 sm:p-6">
          {salary === null && (
            <p className="mb-4 rounded-xl bg-accent-soft p-4 text-sm">
              No salary was found here. Add your monthly salary above, or{" "}
              <button type="button" className={linkButton} onClick={onMoneyIn}>
                find it in money received
              </button>{" "}
              and set its category to Salary.
            </p>
          )}
          <div aria-hidden="true" className="flex h-4 gap-0.5 overflow-hidden rounded-full bg-line">
            {bar.map(([color, value]) =>
              value > 0 ? (
                <span key={color} style={{ width: `${(value / whole) * 100}%`, background: color }} />
              ) : null,
            )}
          </div>
          <dl className="mt-4 grid gap-3 sm:grid-cols-3">
            <Part
              name="Spent"
              testId="Expenses"
              amount={summary.expense}
              share={summary.spent_share}
              color="var(--series-spending)"
              note={`${money(summary.card_expense)} on credit card`}
            />
            <Part
              name="Invested"
              testId="Investments"
              amount={summary.invested}
              share={summary.invested_share}
              color="var(--series-invested)"
              note="SIPs and other investments"
            />
            <Part
              name={overspent ? "Overspent by" : "Left over"}
              testId="Left"
              amount={left === null ? null : left.replace("-", "")}
              share={overspent ? null : summary.left_share}
              color="var(--series-income)"
              note={overspent ? "More went out than the salary" : "Not spent or invested"}
              negative={overspent}
            />
          </dl>
          {saved !== null && (
            <p className="mt-4 text-sm" data-testid="saved-line">
              {saved.startsWith("-") ? (
                <>
                  Spending was <strong>{money(saved.slice(1))}</strong> more than salary.
                </>
              ) : (
                <>
                  Saved <strong>{money(saved)}</strong> (salary minus spending), including what was
                  invested.
                </>
              )}
            </p>
          )}
          <p className="mt-1 text-sm text-muted">
            Other money received: {money(summary.other_income)}, not counted as salary.{" "}
            <button type="button" className={linkButton} onClick={onMoneyIn}>
              View money received
            </button>
          </p>
          {summary.salary !== null && summary.months_without_salary > 0 && (
            <p className="mt-1 text-sm text-negative">
              Months with no salary here: {summary.months_without_salary}. Left over is lower than it
              really was.
            </p>
          )}
        </div>
      )}
    </section>
  );
}
