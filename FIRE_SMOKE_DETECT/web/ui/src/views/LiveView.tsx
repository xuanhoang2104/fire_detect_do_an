import { useEffect, useRef, useState, type FormEvent } from "react";
import { Play, Square } from "lucide-react";
import { api } from "../api/client";
import type { Run, RunDetail, RunState } from "../api/types";
import { AlertBanner } from "../alert/AlertBanner";
import { canAck } from "../alert/levels";
import { ConfirmDialog } from "../components/ConfirmDialog";
import type { EngineModelValue } from "../components/EngineModelFields";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { BTN_DANGER, BTN_PRIMARY } from "../components/ui";
import { CameraPanel } from "./CameraPanel";
import { DetectionSection } from "./DetectionSection";
import { LiveEvents } from "./LiveEvents";
import { IdleNotice, LiveStage, VideoRunNotice } from "./LiveStage";
import type { ViewProps } from "./types";

const STATUS_TEXT: Record<RunState, string> = { running: "Đang chạy", done: "Xong", stopped: "Đã dừng", error: "Lỗi" };
/** A worker stuck (e.g. connecting to the camera) gets a "Buộc dừng" offer after this long. */
const FORCE_AFTER_MS = 15000;
/** Status updates to wait for a just-started run to appear before Start is usable again. */
const START_GUARD_POLLS = 3;

/** Giám sát trực tiếp: level banner, camera stream and readouts first; camera + detection settings beside or below. */
export function LiveView({ statusResp, offline, refreshStatus }: ViewProps) {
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
  const [busy, setBusy] = useState<"start" | "stop" | "force" | null>(null);
  const [runMsg, setRunMsg] = useState<Msg | null>(null);
  const [acking, setAcking] = useState(false);
  const [ackMsg, setAckMsg] = useState<Msg | null>(null);
  const [confirmStop, setConfirmStop] = useState(false);
  const [stopSent, setStopSent] = useState<number | null>(null);
  const [forceFor, setForceFor] = useState<number | null>(null);
  const [endedRun, setEndedRun] = useState<number | null>(null);
  // A started run not yet reported by /api/status: Start stays disabled so a second submit cannot 409.
  const [startGuard, setStartGuard] = useState<{ runId: number; polls: number } | null>(null);
  const stopTimer = useRef<{ runId: number; timer: ReturnType<typeof setTimeout> } | null>(null);
  const liveIdRef = useRef(liveId);

  // Per-session state follows the running live session (adjusted while rendering, not in an effect).
  const [seenLive, setSeenLive] = useState(liveId);
  if (seenLive !== liveId) {
    setSeenLive(liveId);
    if (seenLive != null) setEndedRun(seenLive);
    // A session we did not start here: the last session's end message no longer applies.
    if (liveId != null && startGuard?.runId !== liveId) setRunMsg(null);
    setStopSent(null);
    setForceFor(null);
    setAckMsg(null);
    setConfirmStop(false);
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

  // The single force-stop timer dies with the session it was armed for, and on unmount.
  useEffect(() => {
    liveIdRef.current = liveId;
    if (stopTimer.current && stopTimer.current.runId !== liveId) {
      clearTimeout(stopTimer.current.timer);
      stopTimer.current = null;
    }
  }, [liveId]);
  useEffect(() => () => {
    if (stopTimer.current) clearTimeout(stopTimer.current.timer);
    stopTimer.current = null;
  }, []);

  // Say how the session that was on screen ended (as the old UI did).
  useEffect(() => {
    if (endedRun == null) return;
    const ctrl = new AbortController();
    api<RunDetail>(`/api/runs/${endedRun}`, { signal: ctrl.signal })
      .then(({ run }) => {
        const err = run.summary.error ? ` — ${run.summary.error}` : "";
        setRunMsg({ kind: run.status === "error" ? "error" : "info", text: `Phiên #${run.id}: ${STATUS_TEXT[run.status]}${err}` });
      })
      .catch(() => {});
    return () => ctrl.abort();
  }, [endedRun]);

  const start = async (e: FormEvent) => {
    e.preventDefault();
    if (active || busy || startGuard) return;
    setBusy("start");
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
      setBusy(null);
    }
  };

  const stop = async () => {
    if (liveId == null) return;
    const runId = liveId;
    setBusy("stop");
    try {
      await api(`/api/runs/${runId}/stop`, { method: "POST" });
      setStopSent(runId);
      setRunMsg({ kind: "info", text: "Đang dừng… (worker ghi nốt kết quả)" });
      if (stopTimer.current) clearTimeout(stopTimer.current.timer);
      stopTimer.current = null;
      if (liveIdRef.current === runId) {
        const timer = setTimeout(() => {
          stopTimer.current = null;
          setForceFor(runId);
        }, FORCE_AFTER_MS);
        stopTimer.current = { runId, timer };
      }
      refreshStatus();
    } catch (err) {
      setRunMsg(errorMsg(err));
    } finally {
      setBusy(null);
      setConfirmStop(false);
    }
  };

  const forceStop = async () => {
    if (liveId == null) return;
    setBusy("force");
    try {
      await api(`/api/runs/${liveId}/stop?force=true`, { method: "POST" });
      setForceFor(null);
      refreshStatus();
    } catch (err) {
      setRunMsg(errorMsg(err));
    } finally {
      setBusy(null);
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

  const stopping = stopSent != null && stopSent === liveId;
  const showForce = forceFor != null && forceFor === liveId;
  const eventsRun = liveId ?? endedRun;

  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-[22px] leading-7 font-semibold">Giám sát trực tiếp</h1>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:grid-rows-[auto_1fr] lg:items-start">
        <div className="flex min-w-0 flex-col gap-4 lg:col-start-1 lg:row-start-1">
          <div>
            {videoRun ? (
              <VideoRunNotice runId={videoRun.id} />
            ) : liveRun || offline ? (
              <AlertBanner status={live} offline={offline} onAck={ack} acking={acking} />
            ) : (
              <IdleNotice loading={!statusResp} />
            )}
            <InlineMessage msg={ackMsg} className="[&:not(:empty)]:mt-2" />
          </div>
          <LiveStage live={live} ip={ip} runId={liveId} videoRunning={!!videoRun} />
        </div>

        <form
          onSubmit={start}
          noValidate
          autoComplete="off"
          aria-label="Cấu hình giám sát"
          className="flex flex-col gap-5 rounded-lg border border-line bg-surface p-4 md:p-5 lg:col-start-2 lg:row-span-2 lg:row-start-1"
        >
          <CameraPanel ip={ip} setIp={setIp} liveRunId={liveId} refreshStatus={refreshStatus} />
          <div className="border-t border-line pt-5">
            <DetectionSection idPrefix="live" value={form} onChange={setForm} disabled={!!active} />
          </div>
          <div className="flex flex-col gap-3 border-t border-line pt-5">
            {liveRun ? (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setConfirmStop(true)}
                  disabled={stopping || busy !== null}
                  className={`${BTN_DANGER} flex-1`}
                >
                  <Square size={16} aria-hidden="true" />
                  {stopping ? "Đang dừng…" : "Dừng"}
                </button>
                {showForce && (
                  <button type="button" onClick={forceStop} disabled={busy !== null} className={`${BTN_DANGER} flex-1`}>
                    {busy === "force" ? "Đang gửi…" : "Buộc dừng"}
                  </button>
                )}
              </div>
            ) : (
              <button type="submit" disabled={!!videoRun || busy === "start" || startGuard !== null} className={`${BTN_PRIMARY} w-full`}>
                <Play size={16} aria-hidden="true" />
                {busy === "start" ? "Đang bắt đầu…" : "Bắt đầu giám sát"}
              </button>
            )}
            {showForce && (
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
            className="min-w-0 lg:col-start-1 lg:row-start-2"
          />
        )}
      </div>

      <ConfirmDialog
        open={confirmStop}
        title="Dừng giám sát?"
        confirmLabel="Dừng"
        tone="danger"
        busy={busy === "stop"}
        onConfirm={stop}
        onClose={() => setConfirmStop(false)}
      >
        {`Phiên #${liveId ?? ""} sẽ dừng và lưu kết quả. Camera không còn được theo dõi cho tới khi bạn bắt đầu lại.`}
      </ConfirmDialog>
    </div>
  );
}
