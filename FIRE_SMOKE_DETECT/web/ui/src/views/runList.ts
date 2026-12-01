import type { LevelName, Run, RunKind, RunState } from "../api/types";

export const KIND_TEXT: Record<RunKind, string> = { video: "Video", live: "Trực tiếp" };
export const STATUS_TEXT: Record<RunState, string> = { running: "Đang chạy", done: "Xong", stopped: "Đã dừng", error: "Lỗi" };

/** As the legacy table: "camera <ip>" for an RTSP link, else the file name; the full source goes in a title. */
export function shortSource(source: string): string {
  const host = source.startsWith("rtsp://") ? /@?([\d.]+)(?::\d+)?\//.exec(source)?.[1] : null;
  return host ? `camera ${host}` : (source.split(/[\\/]/).pop() ?? source);
}

export type SortKey = "id" | "started" | "kind" | "source" | "model" | "frames" | "yolo" | "level" | "events" | "status";
export type SortDir = "asc" | "desc";
export interface Sort { key: SortKey; dir: SortDir }
export const DEFAULT_SORT: Sort = { key: "started", dir: "desc" };

const LEVEL_RANK: Record<LevelName, number> = { safe: 0, suspicious: 1, danger: 2 };
const VALUE: Record<SortKey, (r: Run) => number | string> = {
  id: (r) => r.id,
  started: (r) => r.started_at,
  kind: (r) => KIND_TEXT[r.kind],
  source: (r) => shortSource(r.source),
  model: (r) => r.model,
  frames: (r) => r.frames ?? 0,
  yolo: (r) => r.summary.yolo_ratio ?? -1,
  level: (r) => (r.summary.max_level ? LEVEL_RANK[r.summary.max_level] : -1),
  events: (r) => r.n_events ?? 0,
  status: (r) => STATUS_TEXT[r.status],
};

/** Text columns start A→Z; numbers, times and levels start with the largest. */
export const firstDir = (key: SortKey): SortDir =>
  ["kind", "source", "model", "status"].includes(key) ? "asc" : "desc";

/** Ties fall back to start time, then id, in the same direction: flipping the direction exactly reverses the list. */
export function sortRuns(runs: readonly Run[], { key, dir }: Sort): Run[] {
  const val = VALUE[key];
  const sign = dir === "asc" ? 1 : -1;
  const cmp = (a: number | string, b: number | string) =>
    typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b), "vi");
  return [...runs].sort(
    (a, b) => sign * (cmp(val(a), val(b)) || a.started_at - b.started_at || a.id - b.id),
  );
}

export type KindFilter = RunKind | "all";
export type LevelFilter = LevelName | "all";

export const filterRuns = (runs: readonly Run[], kind: KindFilter, level: LevelFilter): Run[] =>
  runs.filter((r) => (kind === "all" || r.kind === kind) && (level === "all" || r.summary.max_level === level));
