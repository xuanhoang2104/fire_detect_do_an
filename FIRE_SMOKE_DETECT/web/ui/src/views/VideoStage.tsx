import { ArrowRight, Clapperboard, Radio } from "lucide-react";
import type { Status } from "../api/types";
import { LevelPill } from "../alert/LevelPill";
import { isLatchedNote } from "../alert/levels";
import { Readout } from "../components/Readout";
import { Skeleton } from "../components/Skeleton";
import { tabHref } from "../components/nav";
import { BTN_SECONDARY } from "../components/ui";
import { Viewer } from "../components/Viewer";
import { fmtNum, fmtPct, fmtT } from "../format";
import { NOTICE } from "./LiveStage";

function CurrentLevel({ st }: { st: Status }) {
  if (st.state === "starting") return <>Đang nạp</>;
  const lv = st.level === "safe" || st.level === "suspicious" || st.level === "danger" ? st.level : "pending";
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <LevelPill level={lv} size="sm" />
      {isLatchedNote(st) && <span className="text-sm font-medium">(đã chốt)</span>}
    </span>
  );
}

/** Share of the file processed (0–1); RTSP sources have no duration, so no bar. */
function Progress({ value }: { value: number }) {
  const pct = Math.round(Math.min(1, Math.max(0, value)) * 100);
  return (
    <div className="flex items-center gap-3">
      <div
        role="progressbar"
        aria-label="Tiến độ xử lý video"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={pct}
        className="h-2 flex-1 overflow-hidden rounded-full bg-line"
      >
        {/* Grows by transform, never by animating width. */}
        <div
          className="h-full origin-left rounded-full bg-muted transition-transform duration-300"
          style={{ transform: `scaleX(${pct / 100})` }}
        />
      </div>
      <span aria-hidden="true" className="tnum w-10 text-right text-sm font-semibold text-ink">{`${pct}%`}</span>
    </div>
  );
}

interface Props {
  /** Status of the running video test only (null otherwise). */
  st: Status | null;
  runId: number | null;
  liveRunning: boolean;
}

/** The processed frames (with boxes) of the running test, its progress and measured values. */
export function VideoStage({ st, runId, liveRunning }: Props) {
  return (
    <>
      <Viewer
        src={runId != null ? `/api/stream.mjpg?run=${runId}` : null}
        label="Khung hình đang xử lý"
        emptyHint={
          liveRunning
            ? "Khung hình chỉ hiện khi đang kiểm thử video."
            : "Chọn video rồi bấm “Chạy kiểm thử”. Khung hình kèm vùng phát hiện sẽ hiện ở đây."
        }
      />
      {st && (
        <section aria-label="Số liệu lần chạy" className="flex flex-col gap-4 rounded-lg border border-line bg-surface px-4 py-3 md:py-4">
          {st.progress != null && <Progress value={st.progress} />}
          <div className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-3">
            <Readout label="Mức hiện tại" value={<CurrentLevel st={st} />} />
            <Readout label="Thời điểm" value={`${fmtT(st.t)} / ${fmtT(st.duration)}`} />
            <Readout label="Tốc độ" value={`${fmtNum(st.fps)} fps`} />
            <Readout label="Khung chạy YOLO" value={fmtPct(st.yolo_ratio)} />
            <Readout label="Độ trễ TB" value={`${fmtNum(st.mean_latency_ms)} ms`} />
            <Readout label="Sự kiện" value={st.events ?? 0} />
          </div>
        </section>
      )}
    </>
  );
}

/** No test running: what the level block will show. */
export function VideoIdleNotice({ loading }: { loading: boolean }) {
  if (loading) return <Skeleton rows={1} rowClass="h-[60px] md:h-[68px]" />;
  return (
    <div role="status" className={NOTICE}>
      <Clapperboard size={24} strokeWidth={1.75} aria-hidden="true" className="shrink-0 text-muted" />
      <div className="min-w-0 flex-1">
        <p className="text-lg leading-7 font-semibold text-ink">Chưa kiểm thử</p>
        <p className="text-sm text-muted">Mức cảnh báo của video sẽ hiện ở đây khi chạy kiểm thử.</p>
      </div>
    </div>
  );
}

/** Only one run at a time: a live session blocks video tests. */
export function LiveRunNotice({ runId }: { runId: number }) {
  return (
    <div role="status" className={NOTICE}>
      <Radio size={24} strokeWidth={1.75} aria-hidden="true" className="shrink-0 text-muted" />
      <p className="min-w-0 flex-1 text-sm font-medium text-ink">{`Đang có phiên giám sát trực tiếp #${runId}. Dừng phiên đó để kiểm thử video.`}</p>
      <a href={tabHref("live")} className={BTN_SECONDARY}>
        Mở tab Giám sát trực tiếp
        <ArrowRight size={16} aria-hidden="true" />
      </a>
    </div>
  );
}
