"use client";

import { useCallback, useEffect, useState } from "react";

import { button, card, quietButton } from "@/components/ui";
import {
  api,
  ApiError,
  type Category,
  type Period,
  type SortGroup,
  type SortGroups,
  type SortSuggestion,
} from "@/lib/api";
import { money, payeeTitle } from "@/lib/format";

/** Sort uncategorised transactions one payee at a time, biggest first. */
export function Sort({
  period,
  title,
  categories,
  onChanged,
  onClose,
}: {
  period: Period;
  title: string;
  categories: Category[];
  onChanged: () => Promise<void>;
  onClose: () => void;
}) {
  const [found, setFound] = useState<SortGroups | null>(null);
  const [suggestions, setSuggestions] = useState<Record<string, SortSuggestion>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  // The period object is rebuilt on each render, so its content is the effect's dependency.
  const periodKey = JSON.stringify(period);

  const show = useCallback((text: string, bad = false) => {
    setMessage(text);
    setFailed(bad);
  }, []);

  const fail = useCallback(
    (caught: unknown) => {
      if (caught instanceof ApiError && caught.status === 401) {
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/login");
        return;
      }
      show(caught instanceof Error ? caught.message : "Something went wrong", true);
    },
    [show],
  );

  const load = useCallback(async () => {
    try {
      setFound(await api.sortGroups(JSON.parse(periodKey) as Period));
    } catch (caught) {
      fail(caught);
    }
  }, [periodKey, fail]);

  useEffect(() => {
    let stale = false;
    api
      .sortGroups(JSON.parse(periodKey) as Period)
      .then((result) => {
        if (!stale) setFound(result);
      })
      .catch(fail);
    return () => {
      stale = true;
    };
  }, [periodKey, fail]);

  async function apply(group: SortGroup, category: Category) {
    setBusy(group.key);
    show("");
    try {
      const done = await api.sortApply(group.transaction_ids, category.id);
      show(`${done.sorted} transaction(s) set to ${category.name}. Future ones from this payee follow.`);
      await load();
      await onChanged();
    } catch (caught) {
      fail(caught);
    } finally {
      setBusy(null);
    }
  }

  async function suggest() {
    setBusy("suggest");
    show("");
    try {
      const list = await api.sortSuggest(period);
      setSuggestions(Object.fromEntries(list.map((item) => [item.key, item])));
      if (list.length === 0) show("No suggestions. Choose the categories yourself.");
    } catch (caught) {
      fail(caught);
    } finally {
      setBusy(null);
    }
  }

  async function acceptAll() {
    if (!found) return;
    setBusy("all");
    show("");
    let sorted = 0;
    try {
      for (const group of found.groups) {
        const wanted = suggestions[group.key];
        if (!wanted) continue;
        const done = await api.sortApply(group.transaction_ids, wanted.category_id);
        sorted += done.sorted;
      }
      show(`${sorted} transaction(s) sorted.`);
      setSuggestions({});
      await load();
      await onChanged();
    } catch (caught) {
      fail(caught);
    } finally {
      setBusy(null);
    }
  }

  const suggested = found?.groups.filter((group) => suggestions[group.key]).length ?? 0;

  return (
    <section className="flex flex-col gap-4" aria-labelledby="sort-title">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="sort-title" className="font-display text-xl font-extrabold">
            Sort by payee · {title}
          </h2>
          <p className="text-sm text-muted">
            {found
              ? `${found.total_transactions} transactions from ${found.total_groups} payees, biggest first. One choice sorts every transaction from that payee, now and later.`
              : "Loading…"}
          </p>
        </div>
        <button type="button" className={quietButton} onClick={onClose}>
          Done
        </button>
      </div>

      {found && found.groups.length > 0 && (
        <div className={`${card} flex flex-col gap-2`}>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" className={quietButton} onClick={suggest} disabled={busy !== null}>
              {busy === "suggest" ? "Asking…" : "Suggest categories with AI"}
            </button>
            {suggested > 0 && (
              <button type="button" className={button} onClick={acceptAll} disabled={busy !== null}>
                Accept all {suggested} suggestions
              </button>
            )}
          </div>
          <p className="text-xs text-muted">
            Suggestions send the payee descriptions shown below (not amounts) to Claude, made by
            Anthropic. Nothing is saved until you accept.
          </p>
        </div>
      )}

      {message && (
        <p
          role={failed ? "alert" : "status"}
          className={`rounded-xl bg-accent-soft p-3 text-sm ${failed ? "text-negative" : ""}`}
        >
          {message}
        </p>
      )}

      {found && found.groups.length === 0 && (
        <p className={`${card} text-sm`}>Everything in {title} has a category.</p>
      )}

      <ul className="flex flex-col gap-3">
        {found?.groups.map((group) => {
          const wanted = suggestions[group.key];
          const allowed = categories.filter(
            (c) => c.category_type !== "INCOME" || group.direction === "CREDIT",
          );
          return (
            <li key={group.key + group.direction} className={`${card} flex flex-col gap-3`}>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="truncate font-semibold">{payeeTitle(group.samples[0] ?? group.key)}</p>
                  <p className="truncate text-xs text-muted">{group.samples[0]}</p>
                  <p className="text-xs text-muted">
                    {group.count} transaction{group.count === 1 ? "" : "s"} ·{" "}
                    {group.direction === "CREDIT" ? "money in" : "money out"}
                  </p>
                </div>
                <p
                  className={`flex-none font-display text-lg font-extrabold tabular-nums ${group.direction === "CREDIT" ? "text-positive" : ""}`}
                >
                  {money(group.total)}
                </p>
              </div>
              {wanted && (
                <div className="flex flex-wrap items-center gap-2 rounded-xl bg-accent-soft p-2 text-sm">
                  <span>
                    Suggested: <strong>{wanted.category}</strong>
                  </span>
                  <button
                    type="button"
                    className={quietButton}
                    disabled={busy !== null}
                    onClick={() => {
                      const category = categories.find((c) => c.id === wanted.category_id);
                      if (category) void apply(group, category);
                    }}
                  >
                    Accept
                  </button>
                </div>
              )}
              <select
                aria-label={`Category for ${payeeTitle(group.samples[0] ?? group.key)}`}
                className="min-h-11 w-full rounded-lg border border-line bg-surface px-3 text-sm"
                value=""
                disabled={busy !== null}
                onChange={(event) => {
                  const category = categories.find((c) => c.id === event.target.value);
                  if (category) void apply(group, category);
                }}
              >
                <option value="">{busy === group.key ? "Saving…" : "Choose category"}</option>
                {allowed.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
            </li>
          );
        })}
      </ul>
      {found && found.total_groups > found.groups.length && (
        <p className="text-xs text-muted">
          Showing the {found.groups.length} biggest payees. The rest appear as you sort these.
        </p>
      )}
    </section>
  );
}
