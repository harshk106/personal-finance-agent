import { card } from "@/components/ui";
import type { Flow, FlowPart } from "@/lib/api";
import { money } from "@/lib/format";

const ROW = 52;
const WIDTH = 100;
const COLOR: Record<FlowPart["kind"], string> = {
  spending: "var(--series-spending)",
  invested: "var(--series-invested)",
  left: "var(--series-income)",
  overspent: "var(--negative)",
};
// Numbers here only size the picture. Every figure shown is the backend's string.
const size = (value: string) => Math.max(Number(value), 0);

/** Where the salary went: one band from the salary to each place its money ended up. */
export function MoneyFlow({ flow, title }: { flow: Flow; title: string }) {
  const { parts } = flow;
  if (parts.length === 0) return null;
  const outflow = parts.reduce((sum, part) => sum + size(part.amount), 0);
  const whole = Math.max(flow.salary ? size(flow.salary) : 0, outflow, 1);
  const height = parts.length * ROW;

  const thicks = parts.map((part) => Math.max((size(part.amount) / whole) * height, 2));
  const bands = parts.map((part, index) => {
    const thick = thicks[index];
    const from = thicks.slice(0, index).reduce((sum, value) => sum + value, 0);
    const centre = index * ROW + ROW / 2;
    const mid = WIDTH / 2;
    const path = [
      `M0 ${from}`,
      `C${mid} ${from} ${mid} ${centre - thick / 2} ${WIDTH} ${centre - thick / 2}`,
      `L${WIDTH} ${centre + thick / 2}`,
      `C${mid} ${centre + thick / 2} ${mid} ${from + thick} 0 ${from + thick}`,
      "Z",
    ].join(" ");
    return { part, path, from, thick };
  });

  return (
    <section className={card} aria-labelledby="flow-title">
      <h2 id="flow-title" className="font-display text-lg font-extrabold">
        Where your salary went · {title}
      </h2>
      <p className="mb-4 text-sm text-muted">
        {flow.salary === null
          ? "No salary found, so shares are of what you spent."
          : `Out of ${money(flow.salary)} salary. Wider means more.`}
      </p>
      <div className="flex gap-3">
        <svg
          aria-hidden="true"
          viewBox={`0 0 ${WIDTH} ${height}`}
          preserveAspectRatio="none"
          className="w-16 flex-none sm:w-28"
          style={{ height }}
        >
          {bands.map(({ part, path }) => (
            <path key={part.kind + part.name} d={path} fill={COLOR[part.kind]} opacity="0.4" />
          ))}
          {bands.map(({ part, from, thick }) => (
            <rect
              key={part.kind + part.name}
              x="0"
              y={from}
              width="4"
              height={thick}
              fill={COLOR[part.kind]}
            />
          ))}
        </svg>
        <ul className="min-w-0 flex-1">
          {parts.map((part) => (
            <li
              key={part.kind + part.name}
              className="flex items-center justify-between gap-3 border-b border-line last:border-0"
              style={{ height: ROW }}
            >
              <span className="flex min-w-0 items-center gap-2 text-sm">
                <span
                  aria-hidden="true"
                  className="h-2.5 w-2.5 flex-none rounded-full"
                  style={{ background: COLOR[part.kind] }}
                />
                <span className="truncate">{part.name}</span>
              </span>
              <span className="flex-none text-right text-sm">
                <strong className="tabular-nums">{money(part.amount)}</strong>
                {part.share !== null && (
                  <span className="block text-xs text-muted">{part.share}%</span>
                )}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
