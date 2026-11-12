/** Self-made number/time formatting (never toLocaleString): same output on every machine. */
const pad = (n: number) => String(n).padStart(2, "0");

/** Seconds → "mm:ss", or "HH:mm:ss" from one hour; null → "–". */
export function fmtT(sec: number | null | undefined): string {
  if (sec == null) return "–";
  const s = Math.max(0, Math.round(sec));
  const h = Math.floor(s / 3600);
  const mmss = `${pad(Math.floor((s % 3600) / 60))}:${pad(s % 60)}`;
  return h ? `${pad(h)}:${mmss}` : mmss;
}

/** Ratio 0–1 → "34%"; null → "–". */
export const fmtPct = (x: number | null | undefined, digits = 0): string =>
  x == null ? "–" : `${(x * 100).toFixed(digits)}%`;

export const fmtNum = (x: number | null | undefined, digits = 1): string =>
  x == null ? "–" : x.toFixed(digits);

/** Epoch seconds → local "dd/MM HH:mm"; null → "–". */
export function fmtDateTime(ts: number | null | undefined): string {
  if (ts == null) return "–";
  const d = new Date(ts * 1000);
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** Epoch seconds → local "HH:mm"; null → "–". */
export function fmtClock(ts: number | null | undefined): string {
  if (ts == null) return "–";
  const d = new Date(ts * 1000);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** Age in seconds → "vừa xong" / "N phút trước" / "N giờ trước" / "N ngày trước"; null → "–". */
export function fmtAgo(sec: number | null | undefined): string {
  if (sec == null) return "–";
  const m = Math.floor(Math.max(0, sec) / 60);
  if (m < 1) return "vừa xong";
  if (m < 60) return `${m} phút trước`;
  const h = Math.floor(m / 60);
  return h < 24 ? `${h} giờ trước` : `${Math.floor(h / 24)} ngày trước`;
}
