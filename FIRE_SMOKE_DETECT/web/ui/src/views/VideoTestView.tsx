import { useCallback, useState, type FormEvent } from "react";
import { Play, Square } from "lucide-react";
import { api } from "../api/client";
import type { Run, RunDetail, RunState } from "../api/types";
import { AlertBanner } from "../alert/AlertBanner";
import { canAck } from "../alert/levels";
import { ConfirmDialog } from "../components/ConfirmDialog";
import type { EngineModelValue } from "../components/EngineModelFields";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { BTN_DANGER, BTN_PRIMARY } from "../components/ui";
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

/** Kiểm thử video: pick a source, run it through the detector, watch levels live, then read the result. */
export function VideoTestView({ statusResp, offline, refreshStatus }: ViewProps) {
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
  /** The video run that just ended: its result replaces the viewer until the next start. */
  const [resultRun, setResultRun] = useState<number | null>(null);
  // A started run not yet reported by /api/status: Start stays disabled so a second submit cannot 409.
  // runId is null when the answer had no id (the dev mock): then any run showing up ends the guard.
  const [startGuard, setStartGuard] = useState<{ runId: number | null; polls: number } | null>(null);
  const ctl = useStopControl(videoId, refreshStatus, setRunMsg);

  // Per-run state follows the running video test (adjusted while rendering, not in an effect).
  const [seenVideo, setSeenVideo] = useState(videoId);
  if (seenVideo !== videoId) {
    setSeenVideo(videoId);
    setResultRun(videoId == null ? seenVideo : null);
    const ours = startGuard && (startGuard.runId == null || startGuard.runId === videoId);
    if (videoId != null && !ours) setRunMsg(null);
    setAckMsg(null);
  }
  const [seenResp, setSeenResp] = useState(statusResp);
  if (seenResp !== statusResp) {
    setSeenResp(statusResp);
    if (startGuard) {
      const shown = active != null && (startGuard.runId == null || active.id === startGuard.runId);
      setStartGuard(shown || startGuard.polls + 1 >= START_GUARD_POLLS ? null : { ...startGuard, polls: startGuard.polls + 1 });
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
    const err = run.summary.error ? ` — ${run.summary.error}` : "";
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
      const run = await api<Partial<Run> | null>("/api/runs", {
        method: "POST",
        body: { kind: "video", source, model: form.model, conf: form.conf, engine: form.engine },
      });
      const id = typeof run?.id === "number" ? run.id : null;
      setStartGuard({ runId: id, polls: 0 });
      setResultRun(null);
      setRunMsg({ kind: "info", text: id != null ? `Đã bắt đầu lần chạy #${id}. Đang nạp model…` : "Đã bắt đầu kiểm thử. Đang nạp model…" });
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

  const showResult = resultRun != null && videoRun == null;
  const edit = <T,>(set: (v: T) => void) => (v: T) => {
    set(v);
    setSourceErr(null);
  };

  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-[22px] leading-7 font-semibold">Kiểm thử video</h1>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start">
        <div className="flex min-w-0 flex-col gap-4">
          {/* With a result on screen and nothing running, the result's own heading leads the column. */}
          {(liveRun || videoRun || offline || !showResult) && (
            <div>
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
          {showResult ? (
            <VideoResult key={resultRun} runId={resultRun} onLoaded={onResult} />
          ) : (
            <VideoStage st={vs} runId={videoId} liveRunning={!!liveRun} />
          )}
        </div>

        <form
          onSubmit={start}
          noValidate
          autoComplete="off"
          aria-label="Cấu hình kiểm thử"
          className="flex flex-col gap-5 rounded-lg border border-line bg-surface p-4 md:p-5"
        >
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
          <div className="border-t border-line pt-5">
            <DetectionSection idPrefix="video" value={form} onChange={setForm} disabled={!!active} />
          </div>
          <div className="flex flex-col gap-3 border-t border-line pt-5">
            {videoRun ? (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => ctl.setConfirm(true)}
                  disabled={ctl.stopping || ctl.busy !== null}
                  className={`${BTN_DANGER} flex-1`}
                >
                  <Square size={16} aria-hidden="true" />
                  {ctl.stopping ? "Đang dừng…" : "Dừng"}
                </button>
                {ctl.showForce && (
                  <button type="button" onClick={ctl.forceStop} disabled={ctl.busy !== null} className={`${BTN_DANGER} flex-1`}>
                    {ctl.busy === "force" ? "Đang gửi…" : "Buộc dừng"}
                  </button>
                )}
              </div>
            ) : (
              <button type="submit" disabled={!!liveRun || starting || startGuard !== null} className={`${BTN_PRIMARY} w-full`}>
                <Play size={16} aria-hidden="true" />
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
