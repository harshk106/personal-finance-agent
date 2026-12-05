"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { card, quietButton } from "@/components/ui";
import {
  api,
  ApiError,
  type Account,
  type Category,
  type CategoryTotal,
  type ImportResult,
  type MonthTotals,
  type Transaction,
  type User,
} from "@/lib/api";
import { money, monthLabel } from "@/lib/format";

import { Categories } from "./Categories";
import { CategoryChart, MonthlyChart } from "./Charts";
import { ImportHistory } from "./ImportHistory";
import { Transactions } from "./Transactions";
import { UploadPanel } from "./UploadPanel";

type Overview = {
  user: User;
  accounts: Account[];
  categories: Category[];
  months: MonthTotals[];
  imports: ImportResult[];
};
type Detail = {
  month: string;
  totals: CategoryTotal[];
  items: Transaction[];
  total: number;
};

async function fetchOverview(): Promise<Overview> {
  const [user, accounts, categories, months, imports] = await Promise.all([
    api.me(),
    api.accounts(),
    api.categories(),
    api.months(),
    api.imports(),
  ]);
  return { user, accounts, categories, months, imports };
}

export function Dashboard() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [picked, setPicked] = useState("");
  const [limit, setLimit] = useState(50);
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");

  const fail = useCallback((caught: unknown) => {
    if (caught instanceof ApiError && caught.status === 401) {
      // A full page load, so nothing from the ended session stays in memory.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/login");
    } else {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    }
  }, []);

  /** Reload after a change, including the figures for the selected month. */
  const loadOverview = useCallback(async () => {
    setOverview(await fetchOverview());
    setVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    fetchOverview().then(setOverview).catch(fail);
  }, [fail]);

  const months = overview?.months ?? [];
  const month = months.some((m) => m.month === picked) ? picked : (months.at(-1)?.month ?? "");

  useEffect(() => {
    if (!month) return;
    let stale = false;
    Promise.all([api.categoryTotals(month), api.transactions(month, limit)])
      .then(([totals, page]) => {
        if (!stale) setDetail({ month, totals, ...page });
      })
      .catch(fail);
    return () => {
      stale = true;
    };
  }, [month, limit, version, fail]);

  async function changeCategory(id: string, categoryId: string | null) {
    setError("");
    try {
      await api.setCategory(id, categoryId);
      await loadOverview();
    } catch (caught) {
      fail(caught);
    }
  }

  async function logOut() {
    try {
      await api.logOut();
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/login");
    } catch (caught) {
      fail(caught);
    }
  }

  if (!overview) {
    return (
      <main className="mx-auto w-full max-w-4xl px-6 py-16 text-sm text-foreground/70">
        {error || "Loading…"}
      </main>
    );
  }

  const current = months.find((m) => m.month === month);

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-5 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Dashboard</h1>
          <p className="text-sm text-foreground/60">{overview.user.full_name || overview.user.email}</p>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <Link href="/guide" className="underline">
            User guide
          </Link>
          <button type="button" onClick={logOut} className={quietButton}>
            Sign out
          </button>
        </div>
      </header>

      {error && (
        <p role="alert" className="text-sm text-rose-600">
          {error}
        </p>
      )}

      <UploadPanel accounts={overview.accounts} onChanged={loadOverview} />

      <ImportHistory
        imports={overview.imports}
        accounts={overview.accounts}
        onUndone={loadOverview}
        onError={fail}
      />

      {!current ? (
        <p className={`${card} text-sm text-foreground/70`}>
          No transactions yet. Add an account and upload a statement to see totals and charts.
        </p>
      ) : (
        <>
          <label className="flex items-center gap-2 text-sm">
            Month
            <select
              value={month}
              onChange={(e) => {
                setPicked(e.target.value);
                setLimit(50);
              }}
              className="rounded-lg border border-black/20 bg-background px-3 py-2 text-sm dark:border-white/25"
            >
              {months.map((m) => (
                <option key={m.month} value={m.month}>
                  {monthLabel(m.month)}
                </option>
              ))}
            </select>
          </label>
          <dl className="grid gap-3 sm:grid-cols-3">
            {[
              ["Income", current.income],
              ["Spending", current.expense],
              ["Savings", current.savings],
            ].map(([title, value]) => (
              <div key={title} className={card}>
                <dt className="text-sm text-foreground/60">{title}</dt>
                <dd className="mt-1 text-2xl font-semibold" data-testid={`total-${title}`}>
                  {money(value)}
                </dd>
              </div>
            ))}
          </dl>
          <MonthlyChart
            months={months}
            selected={month}
            onSelect={(value) => {
              setPicked(value);
              setLimit(50);
            }}
          />
          {detail?.month === month && (
            <>
              <CategoryChart totals={detail.totals} month={month} />
              <Transactions
                month={month}
                items={detail.items}
                total={detail.total}
                categories={overview.categories}
                onCategory={changeCategory}
                onMore={() => setLimit((value) => Math.min(value + 50, 200))}
              />
            </>
          )}
        </>
      )}

      <Categories categories={overview.categories} onChanged={loadOverview} />
    </main>
  );
}
