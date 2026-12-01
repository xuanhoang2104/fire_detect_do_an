import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, FilterX, History } from "lucide-react";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { InlineMessage } from "../components/InlineMessage";
import { Skeleton } from "../components/Skeleton";
import { PageHeader } from "../components/PageHeader";
import { BTN_SECONDARY, CARD, FIELD } from "../components/ui";
import { RunCards } from "./RunCards";
import { RunStatus } from "./RunStatus";
import { RunTable } from "./RunTable";
import {
  DEFAULT_SORT, filterRuns, sortRuns, type KindFilter, type LevelFilter, type Sort,
} from "./runList";
import type { ViewProps } from "./types";
import { RUN_LIMIT, useRunList } from "./useRunList";
import { VideoResult } from "./VideoResult";

const FILTER = "flex min-w-0 flex-1 flex-col gap-1 text-sm text-muted sm:flex-none sm:flex-row sm:items-center sm:gap-2";

/** Lịch sử: every run (newest first), sortable and filterable, in one card; a picked run's full result below it. */
export function HistoryView({ statusResp }: ViewProps) {
  const { runs, error, reload } = useRunList(!!statusResp?.active);
  const [sort, setSort] = useState<Sort>(DEFAULT_SORT);
  const [kind, setKind] = useState<KindFilter>("all");
  const [level, setLevel] = useState<LevelFilter>("all");
  const [selected, setSelected] = useState<number | null>(null);
  // Phones swap the list for a detail page: focus follows (to "Quay lại", then back to the card).
  const focusTo = useRef<"back" | number | null>(null);
  const backRef = useRef<HTMLButtonElement>(null);

  const shown = useMemo(() => (runs ? sortRuns(filterRuns(runs, kind, level), sort) : []), [runs, kind, level, sort]);
  const row = runs?.find((r) => r.id === selected) ?? null;
  const filtered = kind !== "all" || level !== "all";
  // The list is capped: a full page is "the latest N", not the total.
  const total = runs ? (runs.length >= RUN_LIMIT ? `${runs.length} lần chạy gần nhất` : `${runs.length} lần chạy`) : "";

  useEffect(() => {
    const to = focusTo.current;
    focusTo.current = null;
    if (to === "back") backRef.current?.focus();
    else if (to != null) document.querySelector<HTMLElement>(`[data-run="${to}"]`)?.focus();
  }, [selected]);

  const clearFilters = () => {
    setKind("all");
    setLevel("all");
  };

  // Table and cards run edge to edge in the card; the other states get the card's padding.
  let list;
  if (!runs) {
    list = <div className="p-4 md:p-6">{error ? <ErrorState message={error} onRetry={reload} /> : <Skeleton rows={6} />}</div>;
  } else if (!runs.length) {
    list = (
      <EmptyState
        icon={History}
        title="Chưa có lần chạy nào"
        hint="Mỗi lần kiểm thử video hoặc giám sát trực tiếp sẽ được lưu ở đây."
      />
    );
  } else if (!shown.length) {
    list = (
      <EmptyState
        icon={FilterX}
        title="Không có lần chạy nào khớp bộ lọc"
        action={
          <button type="button" onClick={clearFilters} className={BTN_SECONDARY}>
            Bỏ lọc
          </button>
        }
      />
    );
  } else {
    list = (
      <>
        <div className="hidden md:block">
          <RunTable runs={shown} sort={sort} onSort={setSort} selected={selected} onSelect={setSelected} />
        </div>
        <div className="md:hidden">
          <RunCards
            runs={shown}
            selected={selected}
            onSelect={(id) => {
              setSelected(id);
              focusTo.current = "back";
            }}
          />
        </div>
      </>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className={`flex flex-col gap-6 ${selected != null ? "max-md:hidden" : ""}`}>
        <PageHeader
          title="Lịch sử"
          description="Mọi lần kiểm thử video và giám sát trực tiếp, mới nhất trước. Chọn một dòng để xem kết quả."
          aside={
            runs && runs.length > 0 && (
              <p className="tnum text-sm text-muted">
                {filtered ? `${shown.length} / ${total}` : total}
              </p>
            )
          }
        />
        <div className={`${CARD} overflow-hidden`}>
          {runs && runs.length > 0 && (
            <div role="group" aria-label="Bộ lọc" className="flex flex-wrap gap-3 border-b border-line p-4 md:px-6">
              <label className={FILTER}>
                Loại
                <select value={kind} onChange={(e) => setKind(e.target.value as KindFilter)} className={`${FIELD} sm:w-36`}>
                  <option value="all">Tất cả</option>
                  <option value="video">Video</option>
                  <option value="live">Trực tiếp</option>
                </select>
              </label>
              <label className={FILTER}>
                Mức cao nhất
                <select value={level} onChange={(e) => setLevel(e.target.value as LevelFilter)} className={`${FIELD} sm:w-36`}>
                  <option value="all">Tất cả</option>
                  <option value="safe">An toàn</option>
                  <option value="suspicious">Nghi ngờ</option>
                  <option value="danger">Nguy hiểm</option>
                </select>
              </label>
            </div>
          )}
          {runs && error && <InlineMessage msg={{ kind: "error", text: error }} className="px-4 pt-4 md:px-6" />}
          {list}
        </div>
      </div>

      {selected != null && (
        <div className="flex flex-col gap-3">
          <button
            ref={backRef}
            type="button"
            onClick={() => {
              focusTo.current = selected;
              setSelected(null);
            }}
            className={`${BTN_SECONDARY} self-start md:hidden`}
          >
            <ArrowLeft size={16} aria-hidden="true" />
            Quay lại
          </button>
          <VideoResult
            key={selected}
            runId={selected}
            title={`Lần chạy #${selected}`}
            reloadKey={row ? `${row.status}:${row.n_events ?? 0}` : undefined}
            meta={
              row && (
                <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
                  <RunStatus status={row.status} />
                  <span className="font-mono text-xs break-all text-muted">{row.source}</span>
                </p>
              )
            }
          />
        </div>
      )}
    </div>
  );
}
