import { CalendarX } from "lucide-react";
import type { RecentEvent } from "../../api/types";
import { levelLabel } from "../../alert/levels";
import { EmptyState } from "../../components/EmptyState";
import { fmtDateTime } from "../../format";
import { dayEvents, dayX } from "./summary";

/** Track height in px; marks grow from its foot so their height repeats the level (colour is never alone). */
const H = 56;
const PAD = 6;
const BLOCK_W = 6;
const BLOCK_H = { danger: H - 2 * PAD, suspicious: Math.round((H - 2 * PAD) * 0.62) } as const;
const SAFE_H = Math.round((H - 2 * PAD) * 0.34);

const AXIS = [
  { at: 0, label: "−24 giờ" }, { at: 25, label: "−18 giờ" }, { at: 50, label: "−12 giờ" },
  { at: 75, label: "−6 giờ" }, { at: 100, label: "bây giờ" },
] as const;

const BLOCK_CLASS = { danger: "fill-danger", suspicious: "fill-warn stroke-warn-ink" } as const;
const KIND = { live: "Trực tiếp", video: "Video" } as const;

const pct = (x: number) => `${+x.toFixed(3)}%`;
const titleOf = (e: RecentEvent) => [levelLabel(e.level), fmtDateTime(e.ts), e.note].filter(Boolean).join(" · ");

function Mark({ e, now }: { e: RecentEvent; now: number }) {
  const x = pct(dayX(e.ts, now));
  if (e.level === "danger" || e.level === "suspicious") {
    const h = BLOCK_H[e.level];
    return (
      <rect
        data-event={e.id}
        data-level={e.level}
        x={x}
        y={H - PAD - h}
        width={BLOCK_W}
        height={h}
        rx={1.5}
        transform={`translate(${-BLOCK_W / 2} 0)`}
        className={BLOCK_CLASS[e.level]}
        strokeWidth={1}
      >
        <title>{titleOf(e)}</title>
      </rect>
    );
  }
  return (
    <line data-event={e.id} data-level={e.level} x1={x} x2={x} y1={H - PAD - SAFE_H} y2={H - PAD} strokeWidth={2} className="stroke-neutral">
      <title>{titleOf(e)}</title>
    </line>
  );
}

function Legend() {
  return (
    <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted">
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden="true" className="h-3.5 w-1.5 rounded-xs bg-danger" />Nguy hiểm
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden="true" className="h-2.5 w-1.5 rounded-xs border border-warn-ink bg-warn" />Nghi ngờ
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden="true" className="h-2 w-0.5 bg-neutral" />An toàn
      </span>
    </div>
  );
}

/**
 * The last 24 hours as one strip: each level event at its time. Nguy hiểm is a full-height block, Nghi ngờ a shorter
 * one, An toàn a thin neutral tick. Hover shows the time; the same events are in an sr-only table.
 */
export function DayTimeline({ events, now }: { events: RecentEvent[]; now: number }) {
  const shown = dayEvents(events, now);
  if (shown.length === 0) {
    return <EmptyState icon={CalendarX} title="Không có sự kiện trong 24 giờ qua" hint="Mỗi lần mức cảnh báo thay đổi sẽ hiện trên dải này." />;
  }
  return (
    <figure className="m-0">
      <Legend />
      <svg width="100%" height={H} aria-hidden="true" className="block overflow-visible">
        <rect x={0} y={0} width="100%" height={H} rx={10} className="fill-sunken" />
        {AXIS.slice(1, -1).map(({ at }) => (
          <line key={at} x1={`${at}%`} x2={`${at}%`} y1={0} y2={H} strokeWidth={1} className="stroke-line" />
        ))}
        {shown.map((e) => <Mark key={e.id} e={e} now={now} />)}
      </svg>
      <div aria-hidden="true" className="relative mt-2 h-5 text-xs text-muted">
        {AXIS.map(({ at, label }) => (
          <span
            key={at}
            className={`absolute top-0 whitespace-nowrap tnum ${at === 0 ? "" : at === 100 ? "-translate-x-full" : "-translate-x-1/2"}`}
            style={{ left: `${at}%` }}
          >
            {label}
          </span>
        ))}
      </div>
      <table className="sr-only">
        <caption>Sự kiện trong 24 giờ qua, mới nhất trước</caption>
        <thead>
          <tr><th scope="col">Thời điểm</th><th scope="col">Mức</th><th scope="col">Phiên</th><th scope="col">Ghi chú</th></tr>
        </thead>
        <tbody>
          {[...shown].reverse().map((e) => (
            <tr key={e.id}>
              <td>{fmtDateTime(e.ts)}</td>
              <td>{levelLabel(e.level)}</td>
              <td>{`#${e.run_id} (${KIND[e.run_kind]})`}</td>
              <td>{e.note ?? "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
