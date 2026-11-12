import { Activity } from "lucide-react";
import { EmptyState } from "../EmptyState";
import type { HistorySample } from "../../hooks/useStatusHistory";
import { toLinePath } from "./series";

const WIDTH = 600;
const HEIGHT = 120;

interface Props {
  samples: HistorySample[];
  now?: number;
  windowSec?: number;
}

export function RatioChart({ samples, now, windowSec = 600 }: Props) {
  if (samples.length === 0) {
    return (
      <EmptyState
        icon={Activity}
        title="Chưa có dữ liệu tỉ lệ"
        hint="Chưa có dữ liệu — bắt đầu một phiên để theo dõi tỉ lệ lửa và khói."
      />
    );
  }

  const currentNow = now ?? samples[samples.length - 1].t;

  const firePath = toLinePath(samples, "fire", currentNow, WIDTH, HEIGHT, windowSec);
  const smokePath = toLinePath(samples, "smoke", currentNow, WIDTH, HEIGHT, windowSec);

  return (
    <div className="flex flex-col gap-3">
      {/* Legend */}
      <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5 font-medium text-ink">
          <span aria-hidden="true" className="h-0.5 w-4 rounded-full bg-danger" />
          Tỉ lệ khung có lửa
        </span>
        <span className="inline-flex items-center gap-1.5 font-medium text-ink">
          <span aria-hidden="true" className="h-0.5 w-4 border-b border-dashed border-neutral" />
          Tỉ lệ khung có khói
        </span>
      </div>

      {/* SVG Line Chart */}
      <div className="relative flex items-center gap-2">
        <div className="flex h-[120px] flex-col justify-between text-right text-[10px] text-muted tnum w-8 shrink-0 select-none">
          <span>100%</span>
          <span>50%</span>
          <span>0%</span>
        </div>

        <div className="relative h-[120px] w-full overflow-hidden rounded-lg bg-sunken">
          <svg
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            preserveAspectRatio="none"
            className="size-full overflow-visible"
            aria-hidden="true"
          >
            {/* Grid lines */}
            <line x1="0" y1="0" x2={WIDTH} y2="0" strokeWidth="1" className="stroke-line" />
            <line x1="0" y1={HEIGHT / 2} x2={WIDTH} y2={HEIGHT / 2} strokeWidth="1" className="stroke-line" strokeDasharray="3 3" />
            <line x1="0" y1={HEIGHT} x2={WIDTH} y2={HEIGHT} strokeWidth="1" className="stroke-line" />

            {/* Smoke line (neutral/dashed) */}
            {smokePath && (
              <path
                d={smokePath}
                fill="none"
                className="stroke-neutral"
                strokeWidth="2"
                strokeDasharray="4 2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )}

            {/* Fire line (danger) */}
            {firePath && (
              <path
                d={firePath}
                fill="none"
                className="stroke-danger"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            )}
          </svg>
        </div>
      </div>
    </div>
  );
}
