import { useLayoutEffect, useRef, useState } from "react";
import { ChartColumn } from "lucide-react";
import type { RunDetail } from "../api/types";
import { fmtPct } from "../format";
import { EmptyState } from "./EmptyState";

type Minutes = RunDetail["minutes"];

const H = 176; // plot height in px
const PAD = { top: 8, right: 4, bottom: 22, left: 40 };
const TICKS = [0, 0.25, 0.5, 0.75, 1];
const MIN_SLOT = 6; // px per minute; below this the chart scrolls inside its own box
const MAX_BAR = 20;
const LABEL_STEPS = [1, 2, 5, 10, 15, 30, 60, 120, 240, 480, 1440];

const ratio = (part: number, frames: number) => (frames > 0 ? part / frames : 0);

/** Container width in px; 640 until measured (and in jsdom, which has no ResizeObserver). */
function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => setWidth(Math.max(200, Math.floor(entry.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

/**
 * Share of frames with fire / smoke per minute, as two bars side by side (they overlap in time, so
 * they are not stacked). Fire carries the danger tone, smoke stays neutral. One 0–100% axis, 1px grid.
 * Each minute has a <title>; the same numbers are in an sr-only table.
 */
export function MinuteChart({ minutes }: { minutes: Minutes }) {
  if (minutes.length === 0) {
    return <EmptyState icon={ChartColumn} title="Chưa có dữ liệu theo phút" hint="Số liệu được ghi lại sau mỗi phút xử lý." />;
  }
  return <Chart minutes={minutes} />;
}

function Chart({ minutes }: { minutes: Minutes }) {
  const [ref, width] = useWidth();
  const first = Math.min(...minutes.map((m) => m.minute));
  const last = Math.max(...minutes.map((m) => m.minute));
  const slots = last - first + 1;
  const plotW = Math.max(width - PAD.left - PAD.right, slots * MIN_SLOT);
  const slot = plotW / slots;
  const bar = Math.max(1, Math.min(MAX_BAR, Math.floor((slot - 4) / 2)));
  const svgW = PAD.left + plotW + PAD.right;
  const svgH = PAD.top + H + PAD.bottom;
  const y = (r: number) => PAD.top + H - r * H;
  const step = LABEL_STEPS.find((s) => s * slot >= 36) ?? 1440;

  return (
    <figure className="m-0">
      <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className="size-2.5 rounded-xs bg-danger" />% khung có lửa
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span aria-hidden="true" className="size-2.5 rounded-xs bg-neutral" />% khung có khói
        </span>
      </div>
      <div ref={ref} className="overflow-x-auto">
        <svg width={svgW} height={svgH} aria-hidden="true" className="block text-muted">
          {TICKS.map((t) => {
            const ty = Math.round(y(t)) + 0.5;
            return (
              <g key={t}>
                <line x1={PAD.left} x2={svgW - PAD.right} y1={ty} y2={ty} stroke="var(--line)" strokeWidth={1} />
                <text x={PAD.left - 8} y={ty} dy="0.32em" textAnchor="end" fontSize={11} fill="currentColor" className="tnum">
                  {`${t * 100}%`}
                </text>
              </g>
            );
          })}
          {minutes.map((m) => {
            const fire = ratio(m.fire_frames, m.frames);
            const smoke = ratio(m.smoke_frames, m.frames);
            const x0 = PAD.left + (m.minute - first) * slot;
            const gap = bar > 2 ? 2 : 0;
            const bx = Math.round(x0 + (slot - bar * 2 - gap) / 2);
            return (
              <g key={m.minute} data-minute={m.minute}>
                <title>{`Phút ${m.minute}: lửa ${fmtPct(fire)}, khói ${fmtPct(smoke)}`}</title>
                {/* Hit area so the tooltip works on short or zero bars. */}
                <rect x={x0} y={PAD.top} width={slot} height={H} fill="transparent" />
                <rect x={bx} y={y(fire)} width={bar} height={fire * H} fill="var(--danger)" />
                <rect x={bx + bar + gap} y={y(smoke)} width={bar} height={smoke * H} fill="var(--neutral)" />
              </g>
            );
          })}
          {minutes
            .filter((m) => (m.minute - first) % step === 0)
            .map((m) => (
              <text
                key={m.minute}
                x={PAD.left + (m.minute - first + 0.5) * slot}
                y={svgH - 6}
                textAnchor="middle"
                fontSize={11}
                fill="currentColor"
                className="tnum"
              >
                {m.minute}
              </text>
            ))}
        </svg>
      </div>
      <figcaption className="mt-1 text-xs text-muted">Trục ngang: phút thứ, tính từ đầu phiên</figcaption>
      <table className="sr-only">
        <caption>Tỷ lệ khung có lửa và có khói theo từng phút</caption>
        <thead>
          <tr><th scope="col">Phút</th><th scope="col">Lửa</th><th scope="col">Khói</th></tr>
        </thead>
        <tbody>
          {minutes.map((m) => (
            <tr key={m.minute}>
              <th scope="row">{m.minute}</th>
              <td>{fmtPct(ratio(m.fire_frames, m.frames))}</td>
              <td>{fmtPct(ratio(m.smoke_frames, m.frames))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
