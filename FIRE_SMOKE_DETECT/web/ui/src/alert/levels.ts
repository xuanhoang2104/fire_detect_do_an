/** The single source of truth for how alert levels and system states are labelled and styled. */
import {
  CameraOff, Clock3, Flame, Loader, ShieldCheck, TriangleExclamationPoint, WifiOff, type LucideIcon,
} from "lucide-react";
import type { Status } from "../api/types";

export type LevelKey = "safe" | "suspicious" | "danger" | "pending" | "camera_lost" | "offline" | "stale";
export interface LevelStyle { key: LevelKey; label: string; icon: LucideIcon; tone: "safe" | "warn" | "danger" | "neutral"; solid: boolean; dashed: boolean }

const STYLES: Record<LevelKey, LevelStyle> = {
  safe:        { key: "safe", label: "An toàn", icon: ShieldCheck, tone: "safe", solid: false, dashed: false },
  suspicious:  { key: "suspicious", label: "Nghi ngờ", icon: TriangleExclamationPoint, tone: "warn", solid: false, dashed: false },
  danger:      { key: "danger", label: "Nguy hiểm", icon: Flame, tone: "danger", solid: true, dashed: false },
  pending:     { key: "pending", label: "Chưa kết luận", icon: Loader, tone: "neutral", solid: false, dashed: false },
  camera_lost: { key: "camera_lost", label: "Mất camera", icon: CameraOff, tone: "neutral", solid: false, dashed: true },
  offline:     { key: "offline", label: "Mất kết nối máy chủ", icon: WifiOff, tone: "neutral", solid: false, dashed: true },
  stale:       { key: "stale", label: "Bộ xử lý không phản hồi", icon: Clock3, tone: "neutral", solid: false, dashed: true },
};

export const levelStyle = (k: LevelKey): LevelStyle => STYLES[k];

export function levelLabel(level: string | null | undefined): string {
  return level === "safe" || level === "suspicious" || level === "danger" ? STYLES[level].label : STYLES.pending.label;
}

/** Main level first, then system states. "Camera lost"/"offline" never hide Danger. */
export function displayLevels(st: Status | null, opts: { offline: boolean }): LevelKey[] {
  if (!st) return opts.offline ? ["offline"] : [];
  const lv = st.level;
  const out: LevelKey[] = [lv === "safe" || lv === "suspicious" || lv === "danger" ? lv : "pending"];
  if (st.state === "camera_lost") out.push("camera_lost");
  if (opts.offline) out.push("offline");
  else if (st.stale) out.push("stale");
  return out;
}

export const canAck = (st: Status | null): boolean => !!st && (st.level === "danger" || !!st.latched);
export const isLatchedNote = (st: Status | null): boolean => !!st && !!st.latched && st.observed !== "danger";
