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
