import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { errorMsg, type Msg } from "../components/InlineMessage";

/** A worker that ignores the stop (e.g. stuck connecting to the camera) gets a "Buộc dừng" offer after this long. */
const FORCE_AFTER_MS = 15000;

/**
 * Stop (after a confirm), then "Buộc dừng" if the run is still there 15 s later, for the running session
 * `runId` (LiveView and VideoTestView). One force-stop timer, which dies with its run and on unmount.
 */
export function useStopControl(runId: number | null, refreshStatus: () => void, say: (m: Msg) => void) {
  const [busy, setBusy] = useState<"stop" | "force" | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [stopSent, setStopSent] = useState<number | null>(null);
  const [forceFor, setForceFor] = useState<number | null>(null);
  const timer = useRef<{ runId: number; timer: ReturnType<typeof setTimeout> } | null>(null);
  const runIdRef = useRef(runId);

  // Per-run state follows the running session (adjusted while rendering, not in an effect).
  const [seen, setSeen] = useState(runId);
  if (seen !== runId) {
    setSeen(runId);
    setStopSent(null);
    setForceFor(null);
    setConfirm(false);
  }

  useEffect(() => {
    runIdRef.current = runId;
    if (timer.current && timer.current.runId !== runId) {
      clearTimeout(timer.current.timer);
      timer.current = null;
    }
  }, [runId]);
  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current.timer);
    timer.current = null;
  }, []);

  const stop = async () => {
    if (runId == null) return;
    const id = runId;
    setBusy("stop");
    try {
      await api(`/api/runs/${id}/stop`, { method: "POST" });
      setStopSent(id);
      say({ kind: "info", text: "Đang dừng… (worker ghi nốt kết quả)" });
      if (timer.current) clearTimeout(timer.current.timer);
      timer.current = null;
      if (runIdRef.current === id) {
        const t = setTimeout(() => {
          timer.current = null;
          setForceFor(id);
        }, FORCE_AFTER_MS);
        timer.current = { runId: id, timer: t };
      }
      refreshStatus();
    } catch (err) {
      say(errorMsg(err));
    } finally {
      setBusy(null);
      setConfirm(false);
    }
  };

  const forceStop = async () => {
    if (runId == null) return;
    setBusy("force");
    try {
      await api(`/api/runs/${runId}/stop?force=true`, { method: "POST" });
      setForceFor(null);
      refreshStatus();
    } catch (err) {
      say(errorMsg(err));
    } finally {
      setBusy(null);
    }
  };

  return {
    busy,
    confirm,
    setConfirm,
    stop,
    forceStop,
    stopping: stopSent != null && stopSent === runId,
    showForce: forceFor != null && forceFor === runId,
  };
}
