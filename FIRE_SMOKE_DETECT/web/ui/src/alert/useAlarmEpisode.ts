import { useCallback, useState } from "react";
import type { Status } from "../api/types";

export interface AlarmEpisodeState {
  inDanger: boolean;
  episode: number;
  open: boolean;
  minimize: () => void;
}

/**
 * Tracks critical danger episodes for active monitoring sessions.
 * Whenever the active status transitions into "danger", the episode increments and the alarm modal opens.
 * The user can minimize the overlay during an ongoing danger without closing it permanently;
 * leaving danger closes it, and a new danger episode will re-open it.
 */
export function useAlarmEpisode(activeStatus: Status | null): AlarmEpisodeState {
  const inDanger = Boolean(activeStatus && activeStatus.level === "danger");
  const [prevDanger, setPrevDanger] = useState(false);
  const [episode, setEpisode] = useState(0);
  const [open, setOpen] = useState(false);

  if (inDanger !== prevDanger) {
    setPrevDanger(inDanger);
    if (inDanger) {
      setEpisode((e) => e + 1);
      setOpen(true);
    } else {
      setOpen(false);
    }
  }

  const minimize = useCallback(() => {
    setOpen(false);
  }, []);

  return {
    inDanger,
    episode,
    open,
    minimize,
  };
}
