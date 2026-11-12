import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { RunDetail } from "../api/types";
import { EventGrid } from "../components/EventGrid";
import { ErrorState } from "../components/ErrorState";
import { Skeleton } from "../components/Skeleton";
import { CARD, SECTION_TITLE } from "../components/ui";

interface Props {
  runId: number;
  /** status.events: the list is fetched again only when this changes (or the run ends). */
  eventsCount: number;
  running: boolean;
  className?: string;
}

/** Snapshot grid of one live session; stays on screen after the session ends. */
export function LiveEvents({ runId, eventsCount, running, className = "" }: Props) {
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [error, setError] = useState<{ runId: number; message: string } | null>(null);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    api<RunDetail>(`/api/runs/${runId}`, { signal: ctrl.signal })
      .then((d) => {
        setDetail(d);
        setError(null);
      })
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setError({ runId, message: e instanceof Error ? e.message : String(e) });
      });
    return () => ctrl.abort();
  }, [runId, eventsCount, running, retry]);

  const mine = detail?.run.id === runId ? detail : null;
  const failed = error?.runId === runId ? error.message : null;

  return (
    <section aria-labelledby="live-events-h" className={`${CARD} p-4 md:p-6 ${className}`}>
      <h2 id="live-events-h" className={`mb-4 ${SECTION_TITLE}`}>
        {running ? "Sự kiện của phiên này" : `Sự kiện của phiên #${runId}`}
      </h2>
      {failed ? (
        <ErrorState
          message={failed}
          onRetry={() => {
            setError(null);
            setRetry((n) => n + 1);
          }}
        />
      ) : mine ? (
        <EventGrid events={mine.events} relDir={mine.rel_dir} />
      ) : (
        <Skeleton rows={2} rowClass="h-24" />
      )}
    </section>
  );
}
