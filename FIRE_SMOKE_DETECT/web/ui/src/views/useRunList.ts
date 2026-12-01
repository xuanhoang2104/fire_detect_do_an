import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { Run, RunsResponse } from "../api/types";
import { usePoll } from "../hooks/usePoll";

/**
 * GET /api/runs?limit=50: once on mount, every 5 s while a run is active (its row changes), and once more
 * when the active run ends (its final status and summary). Earlier rows stay on screen while reloading.
 */
/** Runs fetched per load: a full page means older runs exist that are not listed. */
export const RUN_LIMIT = 50;

export function useRunList(active: boolean) {
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);

  const load = useCallback(
    (signal: AbortSignal) =>
      api<RunsResponse>(`/api/runs?limit=${RUN_LIMIT}`, { signal }).then(
        (r) => {
          if (signal.aborted) return;
          setRuns(r.runs);
          setError(null);
        },
        (e: unknown) => {
          if (!signal.aborted) setError(e instanceof Error ? e.message : String(e));
        },
      ),
    [],
  );

  const poll = usePoll(load, 5000, { enabled: active });

  // Nothing running: one load on mount, on retry, and when the active run has just ended.
  useEffect(() => {
    if (active) return;
    const ctrl = new AbortController();
    void load(ctrl.signal);
    return () => ctrl.abort();
  }, [active, retry, load]);

  const { refresh } = poll;
  // Retry after a failed first load: back to the skeleton while it reloads.
  const reload = useCallback(() => {
    setError(null);
    if (active) refresh();
    else setRetry((n) => n + 1);
  }, [active, refresh]);
  return { runs, error, reload };
}
