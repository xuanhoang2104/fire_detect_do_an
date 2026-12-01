import type { LevelKey } from "../../alert/levels";
import { levelLabel } from "../../alert/levels";
import type { HistorySample } from "../../hooks/useStatusHistory";

export interface LevelSegment {
  level: LevelKey;
  start: number;
  end: number;
  durationSec: number;
}

const MAX_GAP_SEC = 3.0;

/**
 * Merges consecutive status samples of the same level into continuous segments.
 * A gap > 3s between consecutive samples splits into a separate segment to reveal data drops/offline gaps.
 * A null level is treated as "pending".
 */
export function toSegments(samples: HistorySample[]): LevelSegment[] {
  if (samples.length === 0) return [];
  const segs: LevelSegment[] = [];

  let currentLevel: LevelKey = (samples[0].level as LevelKey) ?? "pending";
  let start = samples[0].t;
  let end = samples[0].t;

  for (let i = 1; i < samples.length; i++) {
    const s = samples[i];
    const lvl: LevelKey = (s.level as LevelKey) ?? "pending";
    const gap = s.t - end;

    if (lvl === currentLevel && gap <= MAX_GAP_SEC) {
      end = s.t;
    } else {
      segs.push({
        level: currentLevel,
        start,
        end,
        durationSec: Math.max(1, Math.round(end - start + 1)),
      });
      currentLevel = lvl;
      start = s.t;
      end = s.t;
    }
  }

  segs.push({
    level: currentLevel,
    start,
    end,
    durationSec: Math.max(1, Math.round(end - start + 1)),
  });

  return segs;
}

/** Summarizes total duration per level for an accessible aria-label description. */
export function formatLevelSummary(segs: LevelSegment[]): string {
  if (segs.length === 0) return "Chưa có dữ liệu";
  const totals = new Map<LevelKey, number>();

  for (const s of segs) {
    totals.set(s.level, (totals.get(s.level) ?? 0) + s.durationSec);
  }

  const parts: string[] = [];
  for (const [lvl, sec] of totals.entries()) {
    const mins = Math.round(sec / 60);
    const timeStr = mins > 0 ? `${mins} phút` : `${sec} giây`;
    parts.push(`${levelLabel(lvl)} ${timeStr}`);
  }

  return `10 phút: ${parts.join(", ")}`;
}

/** Computes the SVG path string for fire_ratio or smoke_ratio series. */
export function toLinePath(
  samples: HistorySample[],
  key: "fire" | "smoke",
  now: number,
  width: number,
  height: number,
  windowSec = 600,
): string {
  const windowStart = now - windowSec;
  let path = "";
  let lastT: number | null = null;

  for (const s of samples) {
    if (s.t < windowStart) continue;
    const val = s[key];
    if (val == null) {
      lastT = null;
      continue;
    }

    const x = Math.min(width, Math.max(0, ((s.t - windowStart) / windowSec) * width));
    const clampedVal = Math.min(1, Math.max(0, val));
    const y = (1 - clampedVal) * height;

    const gap = lastT != null ? s.t - lastT : Infinity;
    if (path === "" || gap > MAX_GAP_SEC) {
      path += `M ${x.toFixed(1)} ${y.toFixed(1)}`;
    } else {
      path += ` L ${x.toFixed(1)} ${y.toFixed(1)}`;
    }
    lastT = s.t;
  }

  return path;
}
