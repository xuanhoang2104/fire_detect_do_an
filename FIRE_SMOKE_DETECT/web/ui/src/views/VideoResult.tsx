import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { RunDetail } from "../api/types";
import { ErrorState } from "../components/ErrorState";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { RunResult } from "../components/RunResult";
import { Skeleton } from "../components/Skeleton";

/** POST /api/runs/:id/open plays the file on the server's own screen; the backend refuses (403) other machines. */
const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];
export const canOpenLocally = (hostname: string) => LOCAL_HOSTS.includes(hostname);

interface Props {
  runId: number;
  /** Called with each loaded detail, so the view can say how the run ended. Keep it stable (useCallback). */
  onLoaded: (detail: RunDetail) => void;
  className?: string;
}

/** Result of a finished video test: summary, per-minute chart, event snapshots, and the annotated video. */
export function VideoResult({ runId, onLoaded, className = "" }: Props) {
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [error, setError] = useState<{ runId: number; message: string } | null>(null);
  const [retry, setRetry] = useState(0);
  const [opening, setOpening] = useState(false);
  const [openMsg, setOpenMsg] = useState<Msg | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    api<RunDetail>(`/api/runs/${runId}`, { signal: ctrl.signal })
      .then((d) => {
        setDetail(d);
        setError(null);
        onLoaded(d);
      })
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setError({ runId, message: e instanceof Error ? e.message : String(e) });
      });
    return () => ctrl.abort();
  }, [runId, retry, onLoaded]);

  const mine = detail?.run.id === runId ? detail : null;
  const failed = error?.runId === runId ? error.message : null;

  const open = async () => {
    if (opening) return;
    setOpening(true);
    try {
      await api(`/api/runs/${runId}/open`, { method: "POST" });
      setOpenMsg({ kind: "ok", text: "Đã mở video kết quả trên máy này." });
    } catch (e) {
      setOpenMsg(errorMsg(e));
    } finally {
      setOpening(false);
    }
  };
  const canOpen = !!mine?.video && canOpenLocally(location.hostname);

  return (
    <section aria-labelledby="video-result-h" className={`rounded-lg border border-line bg-surface p-4 md:p-5 ${className}`}>
      <h2 id="video-result-h" className="mb-4 text-base font-semibold text-ink">{`Kết quả lần chạy #${runId}`}</h2>
      {failed ? (
        <ErrorState
          message={failed}
          onRetry={() => {
            setError(null);
            setRetry((n) => n + 1);
          }}
        />
      ) : mine ? (
        <>
          <InlineMessage msg={openMsg} className="[&:not(:empty)]:mb-4" />
          <RunResult detail={mine} onOpenVideo={canOpen ? open : undefined} />
        </>
      ) : (
        <Skeleton rows={3} rowClass="h-24" />
      )}
    </section>
  );
}
