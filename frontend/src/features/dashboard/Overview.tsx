"use client";

import { card, heading, linkButton, quietButton } from "@/components/ui";
import type {
  CategoryTotal,
  Flow,
  MonthTotals,
  Period,
  Profile,
  SalaryChange,
  Summary,
  TransactionQuery,
  Upcoming,
} from "@/lib/api";
import { dayLabel, money, monthLabel } from "@/lib/format";

import { MonthlyChart } from "./Charts";
import { MoneyFlow } from "./MoneyFlow";
import { EditAmount } from "./EditAmount";
import { SalaryFlow } from "./SalaryFlow";
import { SpendList } from "./SpendList";

function Savings({
  profile,
  onBalance,
}: {
  profile: Profile;
  onBalance: (amount: string | null) => Promise<void>;
}) {
  const asOf = profile.bank_balance_on;
  return (
    <section className={`${card} flex flex-col items-start`} aria-labelledby="savings-title">
      <h2 id="savings-title" className="text-sm font-medium text-muted">
        Savings in bank now
      </h2>
      <p
        className="mt-1 font-display text-3xl font-extrabold tabular-nums tracking-tight"
        data-testid="total-Savings"
      >
        {profile.bank_balance === null ? "Not added" : money(profile.bank_balance)}
      </p>
      <p className="mb-3 mt-1 text-xs text-muted">
        {asOf
          ? `${profile.bank_balance_from === "you" ? "Entered by you" : "From your statement"}, as of ${dayLabel(asOf)} ${asOf.slice(0, 4)}`
          : "Add what is in your bank now"}
      </p>
      <EditAmount name="balance" current={profile.bank_balance} onSave={onBalance} />
    </section>
  );
}

function ComingMonths({ upcoming }: { upcoming: Upcoming }) {
  const { months, salary, total } = upcoming;
  if (months.length === 0 || salary === null || total === null) return null;
  return (
    <section className={card} aria-labelledby="coming-title">
      <h2 id="coming-title" className="text-sm font-medium text-muted">
        Salary expected until {monthLabel(months[months.length - 1])}
      </h2>
      <p
        className="mt-1 font-display text-2xl font-extrabold tabular-nums tracking-tight"
        data-testid="total-Expected"
      >
        {money(total)}
      </p>
      <p className="text-xs text-muted">
        {months.length} {months.length === 1 ? "month" : "months"} without figures yet
      </p>
      <ul className="mt-2 divide-y divide-line text-sm">
        {months.map((month) => (
          <li key={month} className="flex justify-between gap-3 py-2">
            <span>{monthLabel(month)}</span>
            <span className="font-semibold tabular-nums">{money(salary)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function MonthTable({
  months,
  selected,
  onMonth,
}: {
  months: MonthTotals[];
  selected: string;
  onMonth: (month: string) => void;
}) {
  const cell = "px-1.5 py-3 text-right tabular-nums sm:px-3";
  const amount = (value: string | null) => (value === null ? "—" : money(value));
  return (
    <section className={`${card} min-w-0 !px-0 !pb-1`} aria-labelledby="months-title">
      <h2 id="months-title" className={`${heading} px-5`}>
        Each month against salary
      </h2>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full text-xs sm:text-sm">
          <thead className="text-xs text-muted">
            <tr className="border-b border-line">
              <th className="py-2 pl-3 text-left font-medium sm:pl-5">Month</th>
              <th className="px-1.5 py-2 text-right font-medium sm:px-3">Salary</th>
              <th className="px-1.5 py-2 text-right font-medium sm:px-3">Spent</th>
              <th className="hidden px-3 py-2 text-right font-medium sm:table-cell">Invested</th>
              <th className="py-2 pl-1.5 pr-3 text-right font-medium sm:pr-5">Left over</th>
            </tr>
          </thead>
          <tbody>
            {[...months].reverse().map((row) => (
              <tr
                key={row.month}
                className={`border-b border-line last:border-0 ${row.month === selected ? "bg-accent-soft" : ""}`}
              >
                <th scope="row" className="whitespace-nowrap py-3 pl-3 text-left sm:pl-5">
                  <button type="button" className={linkButton} onClick={() => onMonth(row.month)}>
                    {monthLabel(row.month)}
                  </button>
                </th>
                <td className={cell}>
                  {amount(row.salary)}
                  {row.salary_source === "entered" && (
                    <span className="block text-xs text-muted">entered</span>
                  )}
                </td>
                <td className={cell}>{money(row.expense)}</td>
                <td className={`hidden sm:table-cell ${cell}`}>{money(row.invested)}</td>
                <td
                  className={`${cell} !pr-3 font-semibold sm:!pr-5 ${row.left?.startsWith("-") ? "text-negative" : ""}`}
                >
                  {amount(row.left)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Overview({
  period,
  title,
  summary,
  totals,
  flow,
  months,
  shownMonths,
  profile,
  upcoming,
  onSalary,
  onBalance,
  onMonth,
  onTransactions,
  onSort,
}: {
  period: Period;
  title: string;
  summary: Summary;
  totals: CategoryTotal[];
  flow: Flow;
  months: MonthTotals[];
  shownMonths: string[];
  profile: Profile;
  upcoming: Upcoming;
  onSalary: (change: SalaryChange) => Promise<void>;
  onBalance: (amount: string | null) => Promise<void>;
  onMonth: (month: string) => void;
  onTransactions: (change: Partial<TransactionQuery>) => void;
  onSort: () => void;
}) {
  const selected = period.mode === "month" ? period.month : "";
  const unsorted = summary.counts.uncategorised;
  return (
    <>
      <SalaryFlow
        mode={period.mode}
        title={title}
        summary={summary}
        profile={profile}
        onSalary={onSalary}
        onMoneyIn={() => onTransactions({ direction: "CREDIT" })}
      />
      <MoneyFlow flow={flow} title={title} />
      <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <SpendList
          key={title}
          period={period}
          summary={summary}
          totals={totals}
          onOpen={(category) => onTransactions({ category })}
        />
        <div className="flex flex-col gap-5">
          {unsorted > 0 && (
            <section className={`${card} !border-accent !bg-accent-soft`}>
              <h2 className="font-display font-bold">
                {unsorted} {unsorted === 1 ? "transaction needs" : "transactions need"} a category
              </h2>
              <p className="mb-3 mt-1 text-sm text-muted">
                Sorting them makes the breakdown accurate.
              </p>
              <button
                type="button"
                className={quietButton}
                onClick={onSort}
              >
                Sort them by payee
              </button>
            </section>
          )}
          <Savings profile={profile} onBalance={onBalance} />
          <ComingMonths upcoming={upcoming} />
          <section className={card}>
            <h2 className="text-sm font-medium text-muted">How spending was paid</h2>
            <dl className="mt-2 divide-y divide-line text-sm">
              {[
                ["Bank and cash", summary.other_expense],
                ["Credit card", summary.card_expense],
                ["Card bills paid from bank", summary.card_bills_paid],
                ...(Number(summary.cash_logged) > 0
                  ? [["Logged cash, counted when withdrawn", summary.cash_logged]]
                  : []),
              ].map(([name, value]) => (
                <div key={name} className="flex justify-between gap-3 py-2">
                  <dt>{name}</dt>
                  <dd className="font-semibold tabular-nums">{money(value)}</dd>
                </div>
              ))}
            </dl>
            <p className="text-xs text-muted">Bill payments are not counted as spending again.</p>
          </section>
        </div>
      </div>
      <MonthTable
        months={months.filter((m) => shownMonths.includes(m.month))}
        selected={selected}
        onMonth={onMonth}
      />
      {period.mode !== "month" && (
        <MonthlyChart shown={shownMonths} months={months} selected="" onSelect={onMonth} />
      )}
    </>
  );
}
