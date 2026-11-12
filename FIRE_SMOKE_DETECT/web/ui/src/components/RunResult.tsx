import { OctagonX, Play } from "lucide-react";
import type { RunDetail } from "../api/types";
import { LevelPill } from "../alert/LevelPill";
import { fmtNum, fmtPct, fmtT } from "../format";
import { EventGrid } from "./EventGrid";
import { MinuteChart } from "./MinuteChart";
import { Readout } from "./Readout";
import { BTN_SECONDARY } from "./ui";

interface Props {
  detail: RunDetail;
  /** Shown as "Mở video trên máy chủ" when given; the view decides (local host + detail.video). */
  onOpenVideo?: () => void;
}

const H3 = "mb-3 text-base font-semibold text-ink";

/** Outcome of one run: highest level, first alert, six figures, per-minute chart, events, output folder. */
export function RunResult({ detail, onOpenVideo }: Props) {
  const { run, events, minutes, rel_dir } = detail;
  const s = run.summary;
  const firstAlert = s.first_alert_t != null ? fmtT(s.first_alert_t) : s.max_level ? "Không có" : "–";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <p className="flex items-center gap-2 text-sm text-muted">
          Mức cao nhất
          {s.max_level ? <LevelPill level={s.max_level} /> : <span className="text-ink">–</span>}
        </p>
        <p className="text-sm text-muted">
          Cảnh báo đầu tiên <span className="tnum ml-1 font-semibold text-ink">{firstAlert}</span>
        </p>
        {onOpenVideo && (
          <button
            type="button"
            onClick={onOpenVideo}
            title="Phát video kết quả bằng trình phát của máy đang chạy FireWatch, không phát trong trình duyệt"
            className={`${BTN_SECONDARY} sm:ml-auto`}
          >
            <Play size={16} aria-hidden="true" />
            Mở video trên máy chủ
          </button>
        )}
      </div>

      {s.error && (
        <p role="alert" className="flex items-start gap-2 rounded-lg bg-sunken px-3 py-2.5 text-sm text-ink">
          <OctagonX size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
          <span className="break-words">{s.error}</span>
        </p>
      )}

      <div className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
        <Readout label="Khung đã xử lý" value={run.frames ?? 0} />
        <Readout label="Khung chạy YOLO" value={fmtPct(s.yolo_ratio, 1)} />
        <Readout label="Tốc độ" value={`${fmtNum(run.fps)} fps`} />
        <Readout label="Tier 0 / YOLO" value={`${fmtNum(s.mean_tier0_ms)} / ${fmtNum(s.mean_tier1_ms)} ms`} />
        <Readout label="Độ trễ TB / khung" value={`${fmtNum(run.mean_latency_ms)} ms`} />
        <Readout label="Model · ngưỡng" value={`${run.model} · ${run.conf}`} />
      </div>

      <section>
        <h3 className={H3}>Theo từng phút</h3>
        <MinuteChart minutes={minutes} />
      </section>

      <section>
        <h3 className={H3}>Sự kiện (lúc mức thay đổi)</h3>
        <EventGrid events={events} relDir={rel_dir} />
      </section>

      <p className="text-xs text-muted">
        Thư mục kết quả <span className="ml-1 font-mono break-all text-ink">{run.out_dir}</span>
      </p>
    </div>
  );
}
