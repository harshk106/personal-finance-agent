import Link from "next/link";
import type { ReactNode } from "react";

import { button, quietButton } from "@/components/ui";
import type { User } from "@/lib/api";

export type Tab = "overview" | "transactions" | "ask" | "manage";

const TABS: [Tab, string, string][] = [
  ["overview", "Overview", "M4 13h6V4H4zm10 7h6V11h-6zM4 20h6v-4H4zM14 8h6V4h-6z"],
  ["transactions", "Transactions", "M4 6h16M4 12h16M4 18h10"],
  ["ask", "Ask", "M5 5h14a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H9l-4 4v-4H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"],
  ["manage", "Manage", "M4 7h9m4 0h3M4 17h3m4 0h9M15 4v6M9 14v6"],
];

export function Shell({
  user,
  tab,
  onTab,
  onUpload,
  onAddExpense,
  onSignOut,
  needsCategory,
  children,
}: {
  user: User;
  tab: Tab;
  onTab: (tab: Tab) => void;
  onUpload: () => void;
  onAddExpense: () => void;
  onSignOut: () => void;
  needsCategory: number;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-screen w-full flex-col lg:flex-row">
      <aside className="flex flex-col gap-3 border-b border-line bg-surface p-4 lg:sticky lg:top-0 lg:h-screen lg:w-64 lg:flex-none lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-2.5">
          <span
            aria-hidden="true"
            className="flex h-9 w-9 flex-none items-center justify-center rounded-xl bg-accent text-lg font-bold text-white"
          >
            ₹
          </span>
          <p className="font-display font-extrabold leading-tight">Personal Finance AI</p>
        </div>
        <div className="grid grid-cols-1 gap-2 lg:mt-3">
          <button type="button" onClick={onAddExpense} className={`${button} max-lg:hidden`}>
            Add expense
          </button>
          <button type="button" onClick={onUpload} className={quietButton}>
            Upload statement
          </button>
        </div>
        <nav
          aria-label="Sections"
          className="flex gap-1 max-lg:fixed max-lg:inset-x-0 max-lg:bottom-0 max-lg:z-20 max-lg:border-t max-lg:border-line max-lg:bg-surface max-lg:px-1 max-lg:pt-1 max-lg:pb-[calc(0.25rem+env(safe-area-inset-bottom))] lg:flex-col"
        >
          {TABS.map(([value, text, icon]) => (
            <button
              key={value}
              type="button"
              aria-current={tab === value ? "page" : undefined}
              onClick={() => onTab(value)}
              className="flex min-h-12 flex-1 flex-col items-center justify-center gap-0.5 rounded-xl px-2 text-xs font-semibold lg:min-h-11 lg:flex-row lg:gap-2 lg:text-sm text-muted aria-[current=page]:bg-accent-soft aria-[current=page]:text-accent-text lg:flex-none lg:justify-start lg:px-3"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                className="h-5 w-5"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d={icon} />
              </svg>
              {text}
              {value === "transactions" && needsCategory > 0 && (
                <span
                  className="rounded-full bg-accent px-1.5 text-xs text-white lg:ml-auto"
                  title={`${needsCategory} need a category in this period`}
                >
                  {needsCategory}
                </span>
              )}
            </button>
          ))}
        </nav>
        <div className="flex items-center justify-between gap-3 text-sm lg:mt-auto lg:flex-col lg:items-start lg:border-t lg:border-line lg:pt-4">
          <p className="min-w-0 max-w-full truncate text-muted">{user.full_name || user.email}</p>
          <div className="flex flex-none gap-4">
            <Link href="/guide" className="underline">
              User guide
            </Link>
            <button type="button" onClick={onSignOut} className="underline">
              Sign out
            </button>
          </div>
        </div>
      </aside>
      <main className="mx-auto flex w-full min-w-0 max-w-5xl flex-col gap-5 px-4 py-6 pb-32 sm:px-8 lg:pb-6">
        {children}
      </main>
      <button
        type="button"
        onClick={onAddExpense}
        aria-label="Add expense"
        className="fixed right-4 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-30 flex h-14 w-14 items-center justify-center rounded-full bg-accent text-3xl leading-none text-white shadow-lg lg:hidden"
      >
        +
      </button>
    </div>
  );
}
