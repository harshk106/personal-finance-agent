import { quietButton } from "@/components/ui";
import type { Period } from "@/lib/api";

const MODES: [Period["mode"], string][] = [
  ["month", "Month"],
  ["fy", "Financial year"],
  ["all", "All time"],
];

export function PeriodPicker({
  mode,
  onMode,
  value,
  options,
  onValue,
  onPrevious,
  onNext,
}: {
  mode: Period["mode"];
  onMode: (mode: Period["mode"]) => void;
  /** The chosen month or year, and the ones that have data, newest first. */
  value: string;
  options: [string, string][];
  onValue: (value: string) => void;
  /** Undefined when there is nothing earlier or later with data. */
  onPrevious?: () => void;
  onNext?: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      {mode === "all" ? (
        <h1 className="font-display text-2xl font-extrabold tracking-tight">All time</h1>
      ) : (
        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="Previous period"
            className={quietButton}
            disabled={!onPrevious}
            onClick={onPrevious}
          >
            ‹
          </button>
          <select
            aria-label={mode === "month" ? "Month" : "Financial year"}
            value={value}
            onChange={(e) => onValue(e.target.value)}
            className="min-h-11 rounded-xl border border-line bg-surface px-3 font-display text-lg font-extrabold"
          >
            {options.map(([key, text]) => (
              <option key={key} value={key}>
                {text}
              </option>
            ))}
          </select>
          <button
            type="button"
            aria-label="Next period"
            className={quietButton}
            disabled={!onNext}
            onClick={onNext}
          >
            ›
          </button>
        </div>
      )}
      <div role="group" aria-label="Period" className="flex flex-wrap gap-1 rounded-xl bg-line/60 p-1">
        {MODES.map(([key, text]) => (
          <button
            key={key}
            type="button"
            aria-pressed={mode === key}
            onClick={() => onMode(key)}
            className="min-h-10 rounded-lg px-3.5 text-sm font-semibold text-muted aria-pressed:bg-surface aria-pressed:text-foreground aria-pressed:shadow-sm"
          >
            {text}
          </button>
        ))}
      </div>
    </div>
  );
}
