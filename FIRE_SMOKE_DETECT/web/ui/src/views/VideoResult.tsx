import { useEffect, useId, useState, type ReactNode } from "react";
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
  onLoaded?: (detail: RunDetail) => void;
  /** Panel heading; defaults to "Kết quả lần chạy #id". */
  title?: string;
  /** A line under the heading (Lịch sử: state and full source). */
  meta?: ReactNode;
  /** A change reloads the detail in place (Lịch sử: the run's row changed while it ran). */
  reloadKey?: string;
  className?: string;
}

/** Result of a finished run (video test, or a run picked in Lịch sử): summary, per-minute chart, event snapshots, the annotated video. */
export function VideoResult({ runId, onLoaded, title, meta, reloadKey, className = "" }: Props) {
  const headingId = useId();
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
        onLoaded?.(d);
      })
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setError({ runId, message: e instanceof Error ? e.message : String(e) });
      });
    return () => ctrl.abort();
  }, [runId, retry, onLoaded, reloadKey]);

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
    <section aria-labelledby={headingId} className={`rounded-lg border border-line bg-surface p-4 md:p-5 ${className}`}>
      <div className="mb-4">
        <h2 id={headingId} className="text-base font-semibold text-ink">{title ?? `Kết quả lần chạy #${runId}`}</h2>
        {meta && <div className="mt-1">{meta}</div>}
      </div>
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
