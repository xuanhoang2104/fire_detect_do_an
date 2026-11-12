import { useEffect, useState } from "react";
import type { FrameInfo, LevelName, StatusResponse } from "../api/types";

export interface HistorySample {
  /** Epoch seconds when the poll arrived. */
  t: number;
  runId: number;
  level: LevelName | null;
  observed: LevelName | null;
  fire: number | null;
  smoke: number | null;
  frame: FrameInfo | null;
}

/** 10 minutes at the 1 s status poll. */
export const HISTORY_SIZE = 600;

/**
 * Rolling buffer of the status polls of the current run (client-side; the backend keeps no series).
 * One sample per new poll result (by identity). With no active run the buffer is kept so the charts
 * stay readable after a session ends; a new run clears it.
 */
export function useStatusHistory(statusResp: StatusResponse | null, offline: boolean): HistorySample[] {
  const [samples, setSamples] = useState<HistorySample[]>([]);
  useEffect(() => {
    const active = statusResp?.active;
    const status = statusResp?.status;
    if (!active || !status || status.run_id !== active.id || offline || status.stale) return;
    const sample: HistorySample = {
      t: Date.now() / 1000,
      runId: active.id,
      level: status.level ?? null,
      observed: status.observed ?? null,
      fire: status.fire_ratio ?? null,
      smoke: status.smoke_ratio ?? null,
      frame: status.frame ?? null,
    };
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the sample is a snapshot of an external poll
    setSamples((prev) => [...(prev[0]?.runId === sample.runId ? prev : []), sample].slice(-HISTORY_SIZE));
    // offline is read only to gate; a flip alone must not add a sample
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusResp]);
  return samples;
}
