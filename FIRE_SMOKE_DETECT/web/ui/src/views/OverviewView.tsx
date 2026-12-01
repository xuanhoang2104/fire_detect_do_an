import { useMemo } from "react";
import { Activity, BellRing, Cctv, Flame, TriangleAlert } from "lucide-react";
import type { ViewProps } from "./types";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { CARD, SECTION_TITLE } from "../components/ui";
import { Viewer } from "../components/Viewer";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { Skeleton } from "../components/Skeleton";
import { EventGrid } from "../components/EventGrid";
import { StatusHero } from "./overview/StatusHero";
import { DayTimeline } from "./overview/DayTimeline";
import { summarize24h } from "./overview/summary";
import { useOverviewData } from "./overview/useOverviewData";
import { fmtAgo } from "../format";

export function OverviewView({ statusResp, offline }: ViewProps) {
  const active = statusResp?.active ?? null;
  const isLive = active?.kind === "live";
  const liveRunId = isLive ? active.id : null;

  const activeKey = active?.id ?? "none";
  const { events, runs, at, error, loading, reload } = useOverviewData(activeKey);

  const summary = useMemo(() => {
    if (!events || !runs || at == null) return null;
    return summarize24h(events, runs, at);
  }, [events, runs, at]);

  const lastAlertDisplay = useMemo(() => {
    if (loading || error || summary?.lastAlertTs == null || at == null) return "–";
    return fmtAgo(at - summary.lastAlertTs);
  }, [loading, error, summary, at]);

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Tổng quan"
        description="Giám sát camera, phát hiện khói và lửa, và lịch sử hoạt động 24 giờ qua."
      />

      {/* Top stage: StatusHero (2 cols on lg) + Camera Viewer (1 col on lg) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <StatusHero
          statusResp={statusResp}
          offline={offline}
          lastAlertTs={summary?.lastAlertTs}
          at={at}
        />
        <div className="flex min-w-0 flex-col">
          {liveRunId != null ? (
            <Viewer
              src={`/api/stream.mjpg?run=${liveRunId}`}
              label="Hình trực tiếp từ camera"
              frameClass="rounded-2xl shadow-card h-full min-h-[220px]"
            />
          ) : (
            <div className={`${CARD} flex h-full min-h-[220px] w-full items-center justify-center p-4`}>
              <EmptyState
                icon={Cctv}
                title="Chưa có hình camera"
                hint="Bắt đầu phiên giám sát để xem camera trực tiếp ở đây."
              />
            </div>
          )}
        </div>
      </div>

      {/* 24-hour headline stat cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 md:gap-5">
        <StatCard
          icon={Activity}
          label="Lần chạy"
          value={loading || error || !summary ? "–" : summary.runs}
        />
        <StatCard
          icon={TriangleAlert}
          label="Sự kiện Nghi ngờ"
          value={loading || error || !summary ? "–" : summary.suspicious}
        />
        <StatCard
          icon={Flame}
          label="Sự kiện Nguy hiểm"
          value={loading || error || !summary ? "–" : summary.danger}
        />
        <StatCard
          icon={BellRing}
          label="Cảnh báo gần nhất"
          value={lastAlertDisplay}
        />
      </div>

      {error ? (
        <div className={`${CARD} p-6`}>
          <ErrorState message={error.message} onRetry={reload} />
        </div>
      ) : (
        <>
          {/* 24-hour activity strip */}
          <section aria-labelledby="timeline-24h-h" className={`${CARD} p-5 md:p-6`}>
            <h2 id="timeline-24h-h" className={SECTION_TITLE}>
              Hoạt động 24 giờ qua
            </h2>
            <div className="mt-4">
              {loading || !events || at == null ? (
                <Skeleton rows={2} rowClass="h-14" />
              ) : (
                <DayTimeline events={events} now={at} />
              )}
            </div>
          </section>

          {/* Latest events with pictures */}
          <section aria-labelledby="latest-events-h" className={`${CARD} p-5 md:p-6`}>
            <h2 id="latest-events-h" className={SECTION_TITLE}>
              Sự kiện mới nhất
            </h2>
            <div className="mt-4">
              {loading || !events ? (
                <Skeleton rows={3} rowClass="h-20" />
              ) : (
                <EventGrid events={events.slice(0, 6)} relDir={null} clock />
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
