import { useCallback, useEffect } from "react";
import { api } from "../../api/client";
import type { EventsResponse, RecentEvent, Run, RunsResponse } from "../../api/types";
import { usePoll } from "../../hooks/usePoll";
import { RUN_LIMIT } from "../useRunList";
import { DAY } from "./summary";

/** /api/events maximum: a full page means the 24 h counts are a lower bound. */
export const EVENT_LIMIT = 1000;
const REFRESH_MS = 30_000;

interface Data { events: RecentEvent[]; runs: Run[]; /** Epoch s when requested: the "now" of the counts. */ at: number }

/**
 * Last 24 h of events (all runs) and the latest runs, every 30 s and again whenever `refreshKey` changes
 * (a run starts or ends, a new event of the running session). Earlier data stays on screen while reloading.
 */
export function useOverviewData(refreshKey: unknown) {
  const load = useCallback(async (signal: AbortSignal): Promise<Data> => {
    const at = Date.now() / 1000;
    const [ev, rs] = await Promise.all([
      api<EventsResponse>(`/api/events?since=${Math.floor(at - DAY)}&limit=${EVENT_LIMIT}`, { signal }),
      api<RunsResponse>(`/api/runs?limit=${RUN_LIMIT}`, { signal }),
    ]);
    return { events: ev.events, runs: rs.runs, at };
  }, []);
  const { data, error, refresh } = usePoll(load, REFRESH_MS);

  // On mount this is a no-op: the first poll is already in flight.
  useEffect(() => refresh(), [refreshKey, refresh]);

  return {
    events: data?.events ?? null,
    runs: data?.runs ?? null,
    at: data?.at ?? null,
    error,
    loading: !data && !error,
    reload: refresh,
  };
}
