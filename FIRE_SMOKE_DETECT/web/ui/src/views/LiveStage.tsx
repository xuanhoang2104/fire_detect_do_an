import { ArrowRight, CameraOff, Cctv, Clapperboard } from "lucide-react";
import type { Status } from "../api/types";
import { Readout } from "../components/Readout";
import { Skeleton } from "../components/Skeleton";
import { tabHref } from "../components/nav";
import { BTN_SECONDARY, CARD, OVERLAY_CHIP as CHIP } from "../components/ui";
import { Viewer } from "../components/Viewer";
import { fmtT } from "../format";

/** Worker phase while not yet (or no longer) streaming normally. */
const PHASE: Record<string, string> = { starting: "Đang khởi động", connecting: "Đang kết nối" };

function telegram(v: string | null | undefined): { value: string; hint?: string } {
  if (v == null) return { value: "Tắt" };
  return v === "on" ? { value: "Đang bật" } : { value: "Lỗi gửi", hint: v };
}

function Overlay({ live, ip }: { live: Status; ip: string }) {
  const lost = live.state === "camera_lost";
  const phase = PHASE[live.state];
  return (
    <>
      <span className={CHIP}>
        {lost ? (
          <CameraOff size={14} aria-hidden="true" />
        ) : (
          !phase && <span aria-hidden="true" className="size-2 rounded-full bg-white" />
        )}
        {lost ? "Mất camera" : phase ?? "Trực tiếp"}
      </span>
      <span className={`${CHIP} tnum`}>{live.camera_ip ?? (ip.trim() || "–")}</span>
      {live.t != null && <span className={`${CHIP} tnum`}>{fmtT(live.t)}</span>}
    </>
  );
}

interface Props {
  /** Status of the running live session only (null otherwise). */
  live: Status | null;
  ip: string;
  runId: number | null;
  videoRunning: boolean;
  className?: string;
}

/** The camera picture with its corner chips in one card; the session's other details along its foot. */
export function LiveStage({ live, ip, runId, videoRunning, className = "" }: Props) {
  const tg = telegram(live?.telegram);
  return (
    <div className={`${CARD} flex flex-col p-2 ${className}`}>
      <Viewer
        src={runId != null ? `/api/stream.mjpg?run=${runId}` : null}
        label="Hình trực tiếp từ camera"
        overlay={live ? <Overlay live={live} ip={ip} /> : undefined}
        emptyHint={
          videoRunning ? "Hình camera chỉ hiện khi có phiên giám sát trực tiếp." : "Nhập IP camera rồi bấm “Bắt đầu giám sát”."
        }
        frameClass="rounded-xl"
      />
      {live && (
        <section aria-label="Chi tiết phiên" className="grid grid-cols-2 gap-x-4 gap-y-3 px-3 pt-3 pb-2 sm:grid-cols-3">
          <Readout label="Camera IP" value={live.camera_ip ?? "–"} />
          <Readout label="Telegram" value={tg.value} hint={tg.hint} />
          <Readout label="Thời gian chạy" value={fmtT(live.t)} />
        </section>
      )}
    </div>
  );
}

export const NOTICE = `flex flex-wrap items-center gap-x-4 gap-y-3 ${CARD} px-4 py-3.5 md:px-6 md:py-5`;

/** No session yet: what this block will show. */
export function IdleNotice({ loading }: { loading: boolean }) {
  if (loading) return <Skeleton rows={1} rowClass="h-[60px] md:h-[68px]" />;
  return (
    <div role="status" className={NOTICE}>
      <Cctv size={24} strokeWidth={1.75} aria-hidden="true" className="shrink-0 text-muted" />
      <div className="min-w-0 flex-1">
        <p className="text-lg leading-7 font-semibold text-ink">Chưa giám sát</p>
        <p className="text-sm text-muted">Mức cảnh báo của camera sẽ hiện ở đây khi phiên giám sát bắt đầu.</p>
      </div>
    </div>
  );
}

/** Only one run at a time: a running video test blocks live monitoring. */
export function VideoRunNotice({ runId }: { runId: number }) {
  return (
    <div role="status" className={NOTICE}>
      <Clapperboard size={24} strokeWidth={1.75} aria-hidden="true" className="shrink-0 text-muted" />
      <p className="min-w-0 flex-1 text-sm font-medium text-ink">{`Đang có phiên kiểm thử video #${runId}. Dừng phiên đó để giám sát.`}</p>
      <a href={tabHref("video")} className={BTN_SECONDARY}>
        Mở tab Kiểm thử video
        <ArrowRight size={16} aria-hidden="true" />
      </a>
    </div>
  );
}
