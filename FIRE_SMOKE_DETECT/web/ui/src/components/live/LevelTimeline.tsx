import { Clock } from "lucide-react";
import type { LevelKey } from "../../alert/levels";
import { levelLabel } from "../../alert/levels";
import { EmptyState } from "../EmptyState";
import type { HistorySample } from "../../hooks/useStatusHistory";
import { formatLevelSummary, toSegments } from "./series";

const LEVEL_BG: Record<LevelKey, string> = {
  safe: "bg-safe",
  suspicious: "bg-warn",
  danger: "bg-danger-solid",
  pending: "bg-neutral",
  camera_lost: "bg-neutral",
  offline: "bg-neutral",
  stale: "bg-neutral",
};

interface Props {
  samples: HistorySample[];
  now?: number;
  windowSec?: number;
}

export function LevelTimeline({ samples, now, windowSec = 600 }: Props) {
  if (samples.length === 0) {
    return (
      <EmptyState
        icon={Clock}
        title="Chưa có diễn biến mức cảnh báo"
        hint="Dữ liệu mức cảnh báo 10 phút gần nhất sẽ xuất hiện ở đây khi phiên chạy."
      />
    );
  }

  const currentNow = now ?? samples[samples.length - 1].t;
  const segs = toSegments(samples);

  const windowStart = currentNow - windowSec;
  const summaryAria = formatLevelSummary(segs);

  return (
    <div className="flex flex-col gap-2">
      <div
        role="img"
        aria-label={summaryAria}
        className="relative h-5 w-full overflow-hidden rounded-lg bg-sunken"
      >
        {segs.map((s, i) => {
          const segStart = Math.max(windowStart, s.start);
          const segEnd = Math.min(currentNow, s.end);
          if (segEnd < windowStart || segStart > currentNow) return null;

          const leftPct = ((segStart - windowStart) / windowSec) * 100;
          const widthPct = Math.max(0.5, ((segEnd - segStart + 1) / windowSec) * 100);
          const bg = LEVEL_BG[s.level] ?? "bg-neutral";

          return (
            <div
              key={i}
              title={`${levelLabel(s.level)} (${s.durationSec}s)`}
              className={`absolute top-0 bottom-0 ${bg}`}
              style={{ left: `${leftPct.toFixed(2)}%`, width: `${widthPct.toFixed(2)}%` }}
            />
          );
        })}
      </div>

      {/* Axis markers */}
      <div className="flex justify-between text-xs text-muted" aria-hidden="true">
        <span>−10 phút</span>
        <span>−5 phút</span>
        <span>bây giờ</span>
      </div>

      {/* Accessible screen reader table */}
      <table className="sr-only">
        <caption>Diễn biến mức cảnh báo 10 phút</caption>
        <thead>
          <tr>
            <th scope="col">Mức cảnh báo</th>
            <th scope="col">Thời lượng (giây)</th>
          </tr>
        </thead>
        <tbody>
          {segs.map((s, i) => (
            <tr key={i}>
              <td>{levelLabel(s.level)}</td>
              <td>{s.durationSec}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
