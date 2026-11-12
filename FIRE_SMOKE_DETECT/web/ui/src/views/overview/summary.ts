import type { LevelName, RecentEvent, Run } from "../../api/types";

/** The overview's window: the last 24 hours, in seconds. */
export const DAY = 86400;

export interface DaySummary {
  runs: number;
  suspicious: number;
  danger: number;
  /** Newest Nghi ngờ / Nguy hiểm event of the window (epoch s); null when there was none. */
  lastAlertTs: number | null;
}

const LEVELS: readonly string[] = ["safe", "suspicious", "danger"] satisfies LevelName[];
const inDay = (ts: number, now: number) => ts >= now - DAY;

/** Runs started and alert events raised in the last 24 h (non-level events such as camera_ip are not counted). */
export function summarize24h(events: RecentEvent[], runs: Run[], now: number): DaySummary {
  let suspicious = 0;
  let danger = 0;
  let lastAlertTs: number | null = null;
  for (const e of events) {
    if (!inDay(e.ts, now) || (e.level !== "suspicious" && e.level !== "danger")) continue;
    if (e.level === "danger") danger += 1;
    else suspicious += 1;
    if (lastAlertTs == null || e.ts > lastAlertTs) lastAlertTs = e.ts;
  }
  return { runs: runs.filter((r) => inDay(r.started_at, now)).length, suspicious, danger, lastAlertTs };
}

/** Horizontal position of `ts` on the 24 h strip, in % (0 = 24 h ago, 100 = now), clamped. */
export function dayX(ts: number, now: number): number {
  return Math.min(100, Math.max(0, ((ts - (now - DAY)) / DAY) * 100));
}

/** Level events (An toàn / Nghi ngờ / Nguy hiểm) of the window, oldest first: Danger is drawn last, on top. */
export function dayEvents(events: RecentEvent[], now: number): RecentEvent[] {
  return events.filter((e) => LEVELS.includes(e.level) && inDay(e.ts, now)).sort((a, b) => a.ts - b.ts);
}
