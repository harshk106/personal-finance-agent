"use client";

import { useCallback, useEffect, useState } from "react";

import { button, card } from "@/components/ui";
import {
  api,
  ApiError,
  type Account,
  type Category,
  type Match,
  type CategoryTotal,
  type Flow,
  type ImportResult,
  type MonthTotals,
  type PayeeRule,
  type Profile,
  type SalaryChange,
  type Upcoming,
  type Period,
  type Summary,
  type Transaction,
  type TransactionQuery,
  type User,
} from "@/lib/api";
import { financialYearLabel, financialYearMonths, financialYearOf, monthLabel } from "@/lib/format";

import { Activity } from "./Activity";
import { Ask } from "./Ask";
import { Categories } from "./Categories";
import { ExpenseDialog } from "./ExpenseDialog";
import { ImportHistory } from "./ImportHistory";
import { Matches } from "./Matches";
import { Overview } from "./Overview";
import { Payees } from "./Payees";
import { PeriodPicker } from "./PeriodPicker";
import { SalaryFlow } from "./SalaryFlow";
import { Sort } from "./Sort";
import { Shell, type Tab } from "./Shell";
import { UploadDialog } from "./UploadDialog";

type Data = {
  user: User;
  accounts: Account[];
  categories: Category[];
  months: MonthTotals[];
  imports: ImportResult[];
  profile: Profile;
  upcoming: Upcoming;
  matches: Match[];
  payees: PayeeRule[];
};
type Figures = { key: string; summary: Summary; totals: CategoryTotal[]; flow: Flow };
type List = { key: string; items: Transaction[]; total: number };

const FIRST_QUERY: TransactionQuery = {
  view: "all",
  direction: "",
  category: "",
  search: "",
  limit: 50,
};

async function fetchOverview(): Promise<Data> {
  const [user, accounts, categories, months, imports, profile, payees, upcoming, matches] = await Promise.all([
    api.me(),
    api.accounts(),
    api.categories(),
    api.months(),
    api.imports(),
    api.profile(),
    api.payees(),
    api.upcoming(),
    api.matches(),
  ]);
  return { user, accounts, categories, months, imports, profile, payees, upcoming, matches };
}

function toPeriod(mode: Period["mode"], value: string): Period {
  if (mode === "month") return { mode, month: value };
  if (mode === "fy") return { mode, year: Number(value) };
  return { mode };
}

/** A click handler that moves to the neighbouring value, or undefined at either end. */
function step<T>(values: T[], current: T, by: number, go: (value: T) => void) {
  const next = values[values.indexOf(current) + by];
  return next === undefined ? undefined : () => go(next);
}

export function Dashboard() {
  const [overview, setOverview] = useState<Data | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [figures, setFigures] = useState<Figures | null>(null);
  const [list, setList] = useState<List | null>(null);
  const [mode, setMode] = useState<Period["mode"]>("month");
  const [pickedMonth, setPickedMonth] = useState("");
  const [pickedYear, setPickedYear] = useState(0);
  const [query, setQuery] = useState(FIRST_QUERY);
  const [uploading, setUploading] = useState(false);
  const [adding, setAdding] = useState(false);
  const [sorting, setSorting] = useState(false);
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");
  const [remember, setRemember] = useState(true);
  const [saving, setSaving] = useState<{ id: string; categoryId: string } | null>(null);
  const [notice, setNotice] = useState<{ text: string; failed: boolean } | null>(null);

  const fail = useCallback((caught: unknown) => {
    if (caught instanceof ApiError && caught.status === 401) {
      // A full page load, so nothing from the ended session stays in memory.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/login");
    } else {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    }
  }, []);

  /** Reload after a change, including the figures for the selected period. */
  const reload = useCallback(async () => {
    setOverview(await fetchOverview());
    setVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    fetchOverview().then(setOverview).catch(fail);
  }, [fail]);

  const months = overview?.months ?? [];
  const withData = months.map((m) => m.month);
  const years = [...new Set(withData.map(financialYearOf))];
  const month = withData.includes(pickedMonth) ? pickedMonth : (withData.at(-1) ?? "");
  const year = years.includes(pickedYear) ? pickedYear : (years.at(-1) ?? 0);
  const value = mode === "month" ? month : mode === "fy" ? String(year) : "";
  const periodKey = `${mode} ${value}`;
  // A search keeps the previous results on screen until the new ones arrive.
  const listKey = `${periodKey} ${query.view} ${query.direction} ${query.category}`;
  const ready = month !== "";

  useEffect(() => {
    if (!ready) return;
    let stale = false;
    const period = toPeriod(mode, value);
    Promise.all([api.summary(period), api.categoryTotals(period), api.flow(period)])
      .then(([summary, totals, flow]) => {
        if (!stale) setFigures({ key: periodKey, summary, totals, flow });
      })
      .catch(fail);
    return () => {
      stale = true;
    };
  }, [ready, mode, value, periodKey, version, fail]);

  useEffect(() => {
    if (!ready) return;
    let stale = false;
    // Wait briefly so that typing a search does not send a request for every letter.
    const timer = setTimeout(
      () => {
        api
          .transactions(toPeriod(mode, value), query)
          .then((page) => {
            if (!stale) setList({ key: listKey, ...page });
          })
          .catch(fail);
      },
      query.search ? 250 : 0,
    );
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [ready, mode, value, listKey, query, version, fail]);

  async function changeCategory(id: string, categoryId: string | null) {
    setSaving({ id, categoryId: categoryId ?? "" });
    setNotice(null);
    try {
      const done = await api.setCategory(id, categoryId, remember);
      await reload();
      setNotice({
        failed: false,
        text:
          done.payee && categoryId
            ? `Saved. Remembered for ${done.payee}; ${done.also_updated} other transactions updated.`
            : "Saved.",
      });
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) fail(caught);
      else {
        const reason = caught instanceof Error ? caught.message : "Something went wrong";
        setNotice({ failed: true, text: `Not saved: ${reason}` });
      }
    } finally {
      setSaving(null);
    }
  }

  async function deleteEntry(item: Transaction) {
    if (!window.confirm(`Delete "${item.raw_description}"? This cannot be undone.`)) return;
    try {
      await api.deleteExpense(item.id);
      await reload();
      setNotice({ failed: false, text: "Deleted." });
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) fail(caught);
      else setNotice({ failed: true, text: `Not deleted: ${String((caught as Error).message)}` });
    }
  }

  const saveSalary = async (change: SalaryChange) => {
    await api.setSalary(change);
    await reload();
  };
  const saveBalance = async (amount: string | null) => {
    await api.setBalance(amount);
    await reload();
  };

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
      <main className="mx-auto w-full max-w-6xl px-6 py-16 text-sm text-muted">
        {error || "Loading…"}
      </main>
    );
  }

  function selectPeriod(change: () => void) {
    change();
    setNotice(null);
    setQuery((q) => ({ ...q, category: "", limit: 50 }));
  }

  const pickMonth = (picked: string) =>
    selectPeriod(() => {
      setPickedMonth(picked);
      setPickedYear(financialYearOf(picked));
      setMode("month");
    });
  const pickYear = (picked: number) => selectPeriod(() => setPickedYear(picked));
  const move = (by: number) =>
    mode === "month" ? step(withData, month, by, pickMonth) : step(years, year, by, pickYear);

  const current = figures?.key === periodKey ? figures : null;
  let title = "All time";
  let coverage = "";
  let shownMonths = withData;
  if (ready && mode === "month") {
    title = monthLabel(month);
    shownMonths = financialYearMonths(financialYearOf(month));
  } else if (ready && mode === "fy") {
    title = financialYearLabel(year);
    coverage = current
      ? `${current.summary.months_with_data} of 12 months have data (April to March)`
      : "";
    shownMonths = financialYearMonths(year);
  } else if (ready && current) {
    coverage = `${current.summary.months_with_data} months of data, ${monthLabel(withData[0])} to ${monthLabel(withData[withData.length - 1])}`;
  }
  const categoryName =
    query.category === "none"
      ? "Uncategorised"
      : (overview.categories.find((c) => c.id === query.category)?.name ?? "");
  const options: [string, string][] =
    mode === "month"
      ? [...withData].reverse().map((m) => [m, monthLabel(m)])
      : [...years].reverse().map((y) => [String(y), financialYearLabel(y)]);

  function showTab(picked: Tab) {
    setTab(picked);
    setSorting(false);
    setNotice(null);
    window.scrollTo(0, 0);
  }

  function showTransactions(change: Partial<TransactionQuery>) {
    setQuery({ ...FIRST_QUERY, ...change });
    showTab("transactions");
  }

  return (
    <Shell
      user={overview.user}
      tab={tab}
      onTab={showTab}
      onUpload={() => setUploading(true)}
      onAddExpense={() => setAdding(true)}
      onSignOut={logOut}
      needsCategory={current?.summary.counts.uncategorised ?? 0}
    >
      {error && (
        <p role="alert" className="text-sm text-negative">
          {error}
        </p>
      )}

      {tab !== "manage" && tab !== "ask" && (
        <Matches matches={overview.matches} onChanged={reload} onError={fail} />
      )}

      {tab === "ask" ? (
        <Ask />
      ) : tab === "manage" ? (
        <>
          <h1 className="font-display text-2xl font-extrabold tracking-tight">Manage</h1>
          <ImportHistory
            imports={overview.imports}
            accounts={overview.accounts}
            onUndone={reload}
            onError={fail}
          />
          <Payees payees={overview.payees} onChanged={reload} onError={fail} />
          <Categories categories={overview.categories} onChanged={reload} />
        </>
      ) : !ready ? (
        <>
          <SalaryFlow
            mode="month"
            title="each month"
            summary={null}
            profile={overview.profile}
            onSalary={saveSalary}
            onMoneyIn={() => showTab("transactions")}
          />
          <div className={`${card} flex flex-col items-center gap-3 !py-14 text-center`}>
            <h1 className="font-display text-2xl font-extrabold">See where your salary goes</h1>
            <p className="max-w-md text-sm text-muted">
              Upload a bank or credit card statement for a month, a year or everything to date.
            </p>
            <button type="button" onClick={() => setUploading(true)} className={button}>
              Upload your first statement
            </button>
          </div>
        </>
      ) : (
        <>
          <div>
            <PeriodPicker
              mode={mode}
              onMode={(picked) => selectPeriod(() => setMode(picked))}
              value={value}
              options={options}
              onValue={(picked) => (mode === "month" ? pickMonth(picked) : pickYear(Number(picked)))}
              onPrevious={move(-1)}
              onNext={move(1)}
            />
            {coverage && <p className="mt-2 text-sm text-muted">{coverage}</p>}
          </div>
          {!current ? (
            <p className="text-sm text-muted">Loading…</p>
          ) : sorting ? (
            <Sort
              period={toPeriod(mode, value)}
              title={title}
              categories={overview.categories}
              onChanged={reload}
              onClose={() => setSorting(false)}
            />
          ) : tab === "overview" ? (
            <Overview
              period={toPeriod(mode, value)}
              title={title}
              summary={current.summary}
              totals={current.totals}
              flow={current.flow}
              months={overview.months}
              shownMonths={shownMonths}
              profile={overview.profile}
              upcoming={overview.upcoming}
              onSalary={saveSalary}
              onBalance={saveBalance}
              onMonth={pickMonth}
              onTransactions={showTransactions}
              onSort={() => setSorting(true)}
            />
          ) : (
            <Activity
              summary={current.summary}
              query={query}
              categoryName={categoryName}
              list={list?.key === listKey ? list : undefined}
              categories={overview.categories}
              onQuery={(change) => setQuery((q) => ({ ...q, ...change }))}
              onCategory={changeCategory}
              onDelete={deleteEntry}
              remember={remember}
              onRemember={setRemember}
              saving={saving}
              notice={notice}
            />
          )}
        </>
      )}

      {adding && (
        <ExpenseDialog
          categories={overview.categories}
          onClose={() => setAdding(false)}
          onAdded={reload}
        />
      )}
      {uploading && <UploadDialog onClose={() => setUploading(false)} onImported={reload} />}
    </Shell>
  );
}
