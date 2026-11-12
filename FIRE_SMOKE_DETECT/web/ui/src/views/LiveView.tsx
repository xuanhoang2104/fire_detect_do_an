import { useEffect, useState, type FormEvent } from "react";
import { Maximize2, Play, Square } from "lucide-react";
import { api } from "../api/client";
import type { Run, RunDetail, RunState } from "../api/types";
import { AlertBanner } from "../alert/AlertBanner";
import { canAck } from "../alert/levels";
import { ConfirmDialog } from "../components/ConfirmDialog";
import type { EngineModelValue } from "../components/EngineModelFields";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { PageHeader } from "../components/PageHeader";
import { RunStats } from "../components/RunStats";
import { BTN_DANGER_LG, BTN_PRIMARY_LG, BTN_SECONDARY, CARD, FORM_BODY, FORM_CARD, FORM_FOOTER, SECTION_TITLE } from "../components/ui";
import { LevelTimeline } from "../components/live/LevelTimeline";
import { RatioChart } from "../components/live/RatioChart";
import { PipelineDiagram } from "../components/live/PipelineDiagram";
import { CameraPanel } from "./CameraPanel";
import { DetectionSection } from "./DetectionSection";
import { LiveEvents } from "./LiveEvents";
import { IdleNotice, LiveStage, VideoRunNotice } from "./LiveStage";
import type { ViewProps } from "./types";
import { useStopControl } from "./useStopControl";

const STATUS_TEXT: Record<RunState, string> = { running: "Đang chạy", done: "Xong", stopped: "Đã dừng", error: "Lỗi" };
/** Status updates to wait for a just-started run to appear before Start is usable again. */
const START_GUARD_POLLS = 3;

/**
 * Giám sát trực tiếp. From lg up: the four headline figures across the top, then level banner, camera card and
 * events on the left, settings on the right. Phones: banner first (DOM order),
 * then figures, picture, settings, events. The settings' action bar stays pinned in view.
 */
export function LiveView({ statusResp, offline, refreshStatus, history }: ViewProps) {
  const active = statusResp?.active ?? null;
  const liveRun = active?.kind === "live" ? active : null;
  const videoRun = active?.kind === "video" ? active : null;
  const st = statusResp?.status ?? null;
  // /api/status keeps the last status.json after a run ends: only the running live session's status counts here.
  const live = liveRun && st?.run_id === liveRun.id ? st : null;
  const liveId = liveRun?.id ?? null;
  const ackable = canAck(live);

  const [ip, setIp] = useState("");
  const [form, setForm] = useState<EngineModelValue>({ engine: "", model: "", conf: 0.25 });
  const [starting, setStarting] = useState(false);
  const [runMsg, setRunMsg] = useState<Msg | null>(null);
  const [acking, setAcking] = useState(false);
  const [ackMsg, setAckMsg] = useState<Msg | null>(null);
  const [endedRun, setEndedRun] = useState<number | null>(null);
  // A started run not yet reported by /api/status: Start stays disabled so a second submit cannot 409.
  const [startGuard, setStartGuard] = useState<{ runId: number; polls: number } | null>(null);
  // Stop / Buộc dừng (one force-stop timer per session), shared with the Video test view.
  const ctl = useStopControl(liveId, refreshStatus, setRunMsg);

  // Per-session state follows the running live session (adjusted while rendering, not in an effect).
  const [seenLive, setSeenLive] = useState(liveId);
  if (seenLive !== liveId) {
    setSeenLive(liveId);
    if (seenLive != null) setEndedRun(seenLive);
    // A session we did not start here: the last session's end message no longer applies.
    if (liveId != null && startGuard?.runId !== liveId) setRunMsg(null);
    setAckMsg(null);
  }
  const [seenResp, setSeenResp] = useState(statusResp);
  if (seenResp !== statusResp) {
    setSeenResp(statusResp);
    if (startGuard) {
      const done = active?.id === startGuard.runId || startGuard.polls + 1 >= START_GUARD_POLLS;
      setStartGuard(done ? null : { ...startGuard, polls: startGuard.polls + 1 });
    }
  }
  // A new alarm makes an earlier "Đã xác nhận" stale.
  const [seenAckable, setSeenAckable] = useState(ackable);
  if (seenAckable !== ackable) {
    setSeenAckable(ackable);
    if (ackable) setAckMsg(null);
  }

  // Say how the session that was on screen ended (as the old UI did).
  useEffect(() => {
    if (endedRun == null) return;
    const ctrl = new AbortController();
    api<RunDetail>(`/api/runs/${endedRun}`, { signal: ctrl.signal })
      .then(({ run }) => {
        const err = run.summary.error ? ` (${run.summary.error})` : "";
        setRunMsg({ kind: run.status === "error" ? "error" : "info", text: `Phiên #${run.id}: ${STATUS_TEXT[run.status]}${err}` });
      })
      .catch(() => {});
    return () => ctrl.abort();
  }, [endedRun]);

  const start = async (e: FormEvent) => {
    e.preventDefault();
    if (active || starting || startGuard) return;
    setStarting(true);
    setRunMsg(null);
    try {
      const run = await api<Run>("/api/runs", {
        method: "POST",
        body: { kind: "live", ip: ip.trim(), model: form.model, conf: form.conf, engine: form.engine },
      });
      setStartGuard({ runId: run.id, polls: 0 });
      setRunMsg({ kind: "info", text: `Đã bắt đầu phiên giám sát #${run.id}. Đang nạp model và kết nối camera…` });
      refreshStatus();
    } catch (err) {
      setRunMsg(errorMsg(err));
    } finally {
      setStarting(false);
    }
  };

  const ack = async () => {
    if (liveId == null) return;
    setAcking(true);
    try {
      await api(`/api/runs/${liveId}/ack`, { method: "POST" });
      setAckMsg({ kind: "ok", text: "Đã xác nhận. Nếu vẫn còn lửa, hệ thống sẽ báo lại ngay." });
      refreshStatus();
    } catch (err) {
      setAckMsg(errorMsg(err));
    } finally {
      setAcking(false);
    }
  };

  const eventsRun = liveId ?? endedRun;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Giám sát trực tiếp"
        description="Xem camera theo thời gian thực và cảnh báo ngay khi phát hiện lửa hoặc khói."
        aside={
          <a
            href="#/tv"
            onClick={(e) => {
              e.preventDefault();
              location.hash = "#/tv";
              void document.documentElement.requestFullscreen?.().catch(() => {});
            }}
            className={`${BTN_SECONDARY} hidden sm:inline-flex`}
          >
            <Maximize2 size={16} aria-hidden="true" />
            Trình chiếu
          </a>
        }
      />
      <div className="grid gap-4 md:gap-5 lg:grid-cols-[minmax(0,1fr)_360px] lg:grid-rows-[auto_auto_auto_1fr]">
        <div className="min-w-0 lg:col-start-1 lg:row-start-2">
          {videoRun ? (
            <VideoRunNotice runId={videoRun.id} />
          ) : liveRun || offline ? (
            <AlertBanner status={live} offline={offline} onAck={ack} acking={acking} />
          ) : (
            <IdleNotice loading={!statusResp} />
          )}
          <InlineMessage msg={ackMsg} className="[&:not(:empty)]:mt-2" />
        </div>
        <RunStats st={live} label="Số liệu phiên" className="lg:col-span-2 lg:row-start-1" />
        <LiveStage
          live={live}
          ip={ip}
          runId={liveId}
          videoRunning={!!videoRun}
          className="min-w-0 lg:col-start-1 lg:row-start-3"
        />

        {/* Diễn biến 10 phút */}
        <section aria-labelledby="live-timeline-h" className={`${CARD} p-5 md:p-6 min-w-0 lg:col-start-1`}>
          <h2 id="live-timeline-h" className={`${SECTION_TITLE} mb-4`}>
            Diễn biến 10 phút
          </h2>
          <div className="flex flex-col gap-6">
            <LevelTimeline samples={history ?? []} />
            <RatioChart samples={history ?? []} />
          </div>
        </section>

        {/* Luồng xử lý */}
        <section aria-labelledby="live-pipeline-h" className={`${CARD} p-5 md:p-6 min-w-0 lg:col-start-1`}>
          <h2 id="live-pipeline-h" className={`${SECTION_TITLE} mb-4`}>
            Luồng xử lý (Cascaded Edge AI)
          </h2>
          <PipelineDiagram
            frame={live?.frame ?? null}
            yoloRatio={live?.yolo_ratio ?? null}
            level={live?.level ?? null}
          />
        </section>

        <form
          onSubmit={start}
          noValidate
          autoComplete="off"
          aria-label="Cấu hình giám sát"
          className={`${FORM_CARD} lg:col-start-2 lg:row-span-3 lg:row-start-2 lg:self-start`}
        >
          <div className={FORM_BODY}>
            <CameraPanel ip={ip} setIp={setIp} liveRunId={liveId} refreshStatus={refreshStatus} />
            <div className="border-t border-line pt-6">
              <DetectionSection idPrefix="live" value={form} onChange={setForm} disabled={!!active} />
            </div>
          </div>
          <div className={FORM_FOOTER}>
            {liveRun ? (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => ctl.setConfirm(true)}
                  disabled={ctl.stopping || ctl.busy !== null}
                  className={`${BTN_DANGER_LG} flex-1`}
                >
                  <Square size={18} aria-hidden="true" />
                  {ctl.stopping ? "Đang dừng…" : "Dừng"}
                </button>
                {ctl.showForce && (
                  <button type="button" onClick={ctl.forceStop} disabled={ctl.busy !== null} className={`${BTN_DANGER_LG} flex-1`}>
                    {ctl.busy === "force" ? "Đang gửi…" : "Buộc dừng"}
                  </button>
                )}
              </div>
            ) : (
              <button type="submit" disabled={!!videoRun || starting || startGuard !== null} className={`${BTN_PRIMARY_LG} w-full`}>
                <Play size={18} aria-hidden="true" />
                {starting ? "Đang bắt đầu…" : "Bắt đầu giám sát"}
              </button>
            )}
            {ctl.showForce && (
              <p className="text-xs text-muted">Tiến trình chưa dừng sau 15 giây. Buộc dừng có thể làm hỏng video kết quả.</p>
            )}
            <InlineMessage msg={runMsg} />
          </div>
        </form>

        {eventsRun != null && (
          <LiveEvents
            runId={eventsRun}
            eventsCount={(st?.run_id === eventsRun ? st.events : 0) ?? 0}
            running={liveId === eventsRun}
            className="min-w-0 lg:col-start-1 lg:row-start-4 lg:self-start"
          />
        )}
      </div>

      <ConfirmDialog
        open={ctl.confirm}
        title="Dừng giám sát?"
        confirmLabel="Dừng"
        tone="danger"
        busy={ctl.busy === "stop"}
        onConfirm={ctl.stop}
        onClose={() => ctl.setConfirm(false)}
      >
        {`Phiên #${liveId ?? ""} sẽ dừng và lưu kết quả. Camera không còn được theo dõi cho tới khi bạn bắt đầu lại.`}
      </ConfirmDialog>
    </div>
  );
}
