"use client";

import { useEffect, useState } from "react";

import { fetchHealth, type HealthResponse } from "@/lib/api";

type State =
  | { kind: "loading" }
  | { kind: "ok"; health: HealthResponse }
  | { kind: "error" };

export function BackendStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((health) => setState({ kind: "ok", health }))
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          console.error(error);
          setState({ kind: "error" });
        }
      });
    return () => controller.abort();
  }, []);

  const label =
    state.kind === "loading"
      ? "Checking backend…"
      : state.kind === "ok"
        ? `Backend ${state.health.status} · v${state.health.version}`
        : "Backend unreachable";

  const dot =
    state.kind === "ok"
      ? "bg-emerald-500"
      : state.kind === "error"
        ? "bg-rose-500"
        : "bg-amber-400";

  return (
    <p
      className="inline-flex w-fit items-center gap-2 rounded-full border border-black/10 px-3 py-1 text-sm text-foreground/70 dark:border-white/15"
      data-testid="backend-status"
    >
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden />
      {label}
    </p>
  );
}
