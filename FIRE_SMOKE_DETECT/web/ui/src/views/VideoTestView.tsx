import { useCallback, useState, type FormEvent } from "react";
import { Play, Square } from "lucide-react";
import { api } from "../api/client";
import type { Run, RunDetail, RunState } from "../api/types";
import { AlertBanner } from "../alert/AlertBanner";
import { canAck } from "../alert/levels";
import { ConfirmDialog } from "../components/ConfirmDialog";
import type { EngineModelValue } from "../components/EngineModelFields";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { PageHeader } from "../components/PageHeader";
import { RunStats } from "../components/RunStats";
import { BTN_DANGER_LG, BTN_PRIMARY_LG, CARD, FORM_BODY, FORM_CARD, FORM_FOOTER, SECTION_TITLE } from "../components/ui";
import { LevelTimeline } from "../components/live/LevelTimeline";
import { RatioChart } from "../components/live/RatioChart";
import { PipelineDiagram } from "../components/live/PipelineDiagram";
import { DetectionSection } from "./DetectionSection";
import type { ViewProps } from "./types";
import { VideoResult } from "./VideoResult";
import { VideoSourceFields, type SourceMode } from "./VideoSourceFields";
import { LiveRunNotice, VideoIdleNotice, VideoStage } from "./VideoStage";
import { useStopControl } from "./useStopControl";

const STATUS_TEXT: Record<RunState, string> = { running: "Đang chạy", done: "Xong", stopped: "Đã dừng", error: "Lỗi" };
const MSG_KIND: Record<RunState, Msg["kind"]> = { running: "info", done: "ok", stopped: "info", error: "error" };
/** Status updates to wait for a just-started run to appear before Start is usable again. */
const START_GUARD_POLLS = 3;
/** Literal class names (Tailwind only generates what it can read). */
const ROW_START: Record<number, string> = { 1: "lg:row-start-1", 2: "lg:row-start-2", 3: "lg:row-start-3" };

/**
 * Kiểm thử video: pick a source, run it through the detector, watch levels live, then read the result.
 * Same frame as Giám sát trực tiếp: while a test runs its four headline figures lead (from lg up; after the banner
 * on phones), the stage or result on the left, settings with a pinned action bar on the right.
 */
export function VideoTestView({ statusResp, offline, refreshStatus, endedVideoRun = null, history }: ViewProps) {
  const active = statusResp?.active ?? null;
  const videoRun = active?.kind === "video" ? active : null;
  const liveRun = active?.kind === "live" ? active : null;
  const st = statusResp?.status ?? null;
  // /api/status keeps the last status.json after a run ends: only the running video test's status counts here.
  const vs = videoRun && st?.run_id === videoRun.id ? st : null;
  const videoId = videoRun?.id ?? null;

  const [mode, setMode] = useState<SourceMode>("list");
  const [picked, setPicked] = useState("");
  const [path, setPath] = useState("");
  const [sourceErr, setSourceErr] = useState<string | null>(null);
  const [form, setForm] = useState<EngineModelValue>({ engine: "", model: "", conf: 0.25 });
  const [starting, setStarting] = useState(false);
  const [runMsg, setRunMsg] = useState<Msg | null>(null);
  const [acking, setAcking] = useState(false);
  const [ackMsg, setAckMsg] = useState<Msg | null>(null);
  // The last ended video test (tracked by App, so it survives a tab switch) is shown until the next Start.
  const [hiddenResult, setHiddenResult] = useState<number | null>(null);
  // A started run not yet reported by /api/status: Start stays disabled so a second submit cannot 409.
  const [startGuard, setStartGuard] = useState<{ runId: number; polls: number } | null>(null);
  const ctl = useStopControl(videoId, refreshStatus, setRunMsg);

  // Per-run state follows the running video test (adjusted while rendering, not in an effect).
  const [seenVideo, setSeenVideo] = useState(videoId);
  if (seenVideo !== videoId) {
    setSeenVideo(videoId);
    // A test we did not start here: the last run's end message no longer applies.
    if (videoId != null && startGuard?.runId !== videoId) setRunMsg(null);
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
  const ackable = canAck(vs);
  const [seenAckable, setSeenAckable] = useState(ackable);
  if (seenAckable !== ackable) {
    setSeenAckable(ackable);
    if (ackable) setAckMsg(null); // a new alarm makes an earlier "Đã xác nhận" stale
  }

  // As the old UI: say how the run ended, from the same detail the result panel shows.
  const onResult = useCallback(({ run }: RunDetail) => {
    const err = run.summary.error ? ` (${run.summary.error})` : "";
    setRunMsg({ kind: MSG_KIND[run.status], text: `Lần chạy #${run.id}: ${STATUS_TEXT[run.status]}${err}` });
  }, []);

  const start = async (e: FormEvent) => {
    e.preventDefault();
    if (active || starting || startGuard) return;
    const source = (mode === "path" ? path : picked).trim();
    if (!source) {
      setSourceErr(mode === "path" ? "Nhập đường dẫn file video hoặc link rtsp://." : "Chọn một video trong danh sách.");
      return;
    }
    setStarting(true);
    setRunMsg(null);
    try {
      const run = await api<Run>("/api/runs", {
        method: "POST",
        body: { kind: "video", source, model: form.model, conf: form.conf, engine: form.engine },
      });
      setStartGuard({ runId: run.id, polls: 0 });
      setHiddenResult(endedVideoRun);
      setRunMsg({ kind: "info", text: `Đã bắt đầu lần chạy #${run.id}. Đang nạp model…` });
      refreshStatus();
    } catch (err) {
      setRunMsg(errorMsg(err));
    } finally {
      setStarting(false);
    }
  };

  const ack = async () => {
    if (videoId == null) return;
    setAcking(true);
    try {
      await api(`/api/runs/${videoId}/ack`, { method: "POST" });
      setAckMsg({ kind: "ok", text: "Đã xác nhận. Nếu vẫn còn lửa, hệ thống sẽ báo lại ngay." });
      refreshStatus();
    } catch (err) {
      setAckMsg(errorMsg(err));
    } finally {
      setAcking(false);
    }
  };

  // Seek bar: the worker jumps there and restarts detection; a failure shows under the level block and rethrows so the
  // bar lets go of the requested position.
  const seek = async (t: number) => {
    if (videoId == null) return;
    try {
      await api(`/api/runs/${videoId}/seek`, { method: "POST", body: { t } });
      setAckMsg(null);
      refreshStatus();
    } catch (err) {
      setAckMsg(errorMsg(err));
      throw err;
    }
  };

  const resultRun =endedVideoRun !== hiddenResult && videoRun == null ? endedVideoRun : null;
  const showResult = resultRun != null;
  const showNotice = !!(liveRun || videoRun || offline || !showResult);
  // From lg up: grid rows taken only by what is on screen (the figures row exists only while a test runs); the form
  // runs to the last (1fr) row, which takes up its extra height.
  const noticeRow = vs ? 2 : 1;
  const stageRow = noticeRow + (showNotice ? 1 : 0);
  const edit = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setSourceErr(null);
  };

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Kiểm thử video"
        description="Chạy một video hoặc luồng RTSP qua bộ phát hiện, theo dõi mức cảnh báo rồi xem kết quả."
      />
      <div className="grid gap-4 md:gap-5 lg:grid-cols-[minmax(0,1fr)_360px] lg:grid-rows-[auto_auto_1fr]">
        {/* With a result on screen and nothing running, the result's own heading leads the column. */}
        {showNotice && (
          <div className={`min-w-0 lg:col-start-1 ${ROW_START[noticeRow]}`}>
            {liveRun ? (
              <LiveRunNotice runId={liveRun.id} />
            ) : videoRun || offline ? (
              <AlertBanner status={vs} offline={offline} onAck={ack} acking={acking} />
            ) : (
              <VideoIdleNotice loading={!statusResp} />
            )}
            <InlineMessage msg={ackMsg} className="[&:not(:empty)]:mt-2" />
          </div>
        )}
        {vs && <RunStats st={vs} label="Số liệu lần chạy" className="lg:col-span-2 lg:row-start-1" />}
        <div className={`min-w-0 lg:col-start-1 lg:self-start ${ROW_START[stageRow]}`}>
          {showResult ? (
            <VideoResult key={resultRun} runId={resultRun} onLoaded={onResult} />
          ) : (
            <div className="flex flex-col gap-4">
              <VideoStage st={vs} runId={videoId} liveRunning={!!liveRun} onSeek={seek} />
              {videoRun && (
                <>
                  <section aria-labelledby="video-timeline-h" className={`${CARD} p-5 md:p-6 min-w-0`}>
                    <h2 id="video-timeline-h" className={`${SECTION_TITLE} mb-4`}>
                      Diễn biến 10 phút
                    </h2>
                    <div className="flex flex-col gap-6">
                      <LevelTimeline samples={history ?? []} />
                      <RatioChart samples={history ?? []} />
                    </div>
                  </section>

                  <section aria-labelledby="video-pipeline-h" className={`${CARD} p-5 md:p-6 min-w-0`}>
                    <h2 id="video-pipeline-h" className={`${SECTION_TITLE} mb-4`}>
                      Luồng xử lý (Cascaded Edge AI)
                    </h2>
                    <PipelineDiagram
                      frame={vs?.frame ?? null}
                      yoloRatio={vs?.yolo_ratio ?? null}
                      level={vs?.level ?? null}
                    />
                  </section>
                </>
              )}
            </div>
          )}
        </div>

        <form
          onSubmit={start}
          noValidate
          autoComplete="off"
          aria-label="Cấu hình kiểm thử"
          className={`${FORM_CARD} lg:col-start-2 lg:row-end-[-1] lg:self-start ${ROW_START[noticeRow]}`}
        >
          <div className={FORM_BODY}>
            <VideoSourceFields
              mode={mode}
              onMode={edit(setMode)}
              picked={picked}
              onPick={edit(setPicked)}
              path={path}
              onPath={edit(setPath)}
              error={sourceErr}
              disabled={!!active}
            />
            <div className="border-t border-line pt-6">
              <DetectionSection idPrefix="video" value={form} onChange={setForm} disabled={!!active} />
            </div>
          </div>
          <div className={FORM_FOOTER}>
            {videoRun ? (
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
              <button type="submit" disabled={!!liveRun || starting || startGuard !== null} className={`${BTN_PRIMARY_LG} w-full`}>
                <Play size={18} aria-hidden="true" />
                {starting ? "Đang bắt đầu…" : "Chạy kiểm thử"}
              </button>
            )}
            {ctl.showForce && (
              <p className="text-xs text-muted">Tiến trình chưa dừng sau 15 giây. Buộc dừng có thể làm hỏng video kết quả.</p>
            )}
            <InlineMessage msg={runMsg} />
          </div>
        </form>
      </div>

      <ConfirmDialog
        open={ctl.confirm}
        title="Dừng kiểm thử?"
        confirmLabel="Dừng"
        tone="danger"
        busy={ctl.busy === "stop"}
        onConfirm={ctl.stop}
        onClose={() => ctl.setConfirm(false)}
      >
        {`Lần chạy #${videoId ?? ""} sẽ dừng. Phần video đã xử lý vẫn được lưu vào kết quả.`}
      </ConfirmDialog>
    </div>
  );
}
