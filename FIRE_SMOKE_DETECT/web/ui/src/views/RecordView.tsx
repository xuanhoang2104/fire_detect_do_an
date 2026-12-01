import { useCallback, useEffect, useState, type FormEvent } from "react";
import { OctagonX, Square, Video } from "lucide-react";
import { api } from "../api/client";
import type { CameraInfo, RecordResponse, RecordStatus } from "../api/types";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { PageHeader } from "../components/PageHeader";
import { BTN_DANGER_LG, BTN_PRIMARY_LG, FIELD, FORM_BODY, FORM_CARD, FORM_FOOTER, LABEL } from "../components/ui";
import { usePoll } from "../hooks/usePoll";
import { RecordFiles, RecordPreview } from "./RecordStage";
import type { ViewProps } from "./types";

const MAX_SECONDS = 3600; // the backend's own limit (pydantic le=3600, which would answer in English)
const SECONDS_ERR = "Thời lượng phải từ 0 đến 3600 giây.";

/** Duration field → seconds, or null when outside 0–3600 ("" = 0 = until Dừng). */
function parseSeconds(v: string): number | null {
  const t = v.trim();
  if (!t) return 0;
  const n = Number(t);
  return Number.isFinite(n) && n >= 0 && n <= MAX_SECONDS ? n : null;
}

/**
 * Quay video: raw camera footage into a folder under DATA/ (no detection, no Telegram, not in Lịch sử).
 * The recorder is polled every second while this tab is open (the view is mounted only then).
 */
export function RecordView({ refreshStatus }: ViewProps) {
  const [ip, setIp] = useState("");
  const [folder, setFolder] = useState("");
  // The folder the file list shows: the field's value once the user leaves it ("" = the backend default).
  const [listFolder, setListFolder] = useState("");
  const [label, setLabel] = useState("");
  const [seconds, setSeconds] = useState("120");
  const [secondsErr, setSecondsErr] = useState(false);
  const [busy, setBusy] = useState<"start" | "stop" | null>(null);
  const [msg, setMsg] = useState<Msg | null>(null);
  // started_at of the recording we follow; its end ("recording" false with this start) is reported once.
  const [watch, setWatch] = useState<number | null>(null);

  const fetchRecord = useCallback(
    (signal: AbortSignal) => api<RecordResponse>(`/api/record?folder=${encodeURIComponent(listFolder)}`, { signal }),
    [listFolder],
  );
  const { data, error, refresh } = usePoll(fetchRecord, 1000);
  useEffect(() => refresh(), [listFolder, refresh]);

  useEffect(() => {
    const ctrl = new AbortController();
    api<CameraInfo>("/api/camera", { signal: ctrl.signal })
      .then((cam) => {
        const saved = cam.ip;
        if (saved) setIp((cur) => cur || saved);
      })
      .catch(() => {}); // the IP stays typeable; Start reports a camera problem itself
    return () => ctrl.abort();
  }, []);

  // Per-response bookkeeping (adjusted while rendering, not in an effect).
  const [seen, setSeen] = useState<RecordResponse | null>(null);
  if (seen !== data && data) {
    setSeen(data);
    if (seen == null && !folder) setFolder(data.default_folder);
    const s = data.status;
    if (s.recording && s.started_at != null) {
      if (watch !== s.started_at) setWatch(s.started_at);
    } else if (watch != null && s.started_at === watch) {
      setWatch(null);
      setMsg(s.error ? { kind: "error", text: `Lỗi: ${s.error}` } : { kind: "ok", text: `Đã lưu ${s.file} (${s.frames ?? 0} khung).` });
    }
  }

  const st = data?.status ?? null;
  const recording = !!st?.recording;
  // Started here but the poll has not caught up yet (an answer from before the start may still land).
  const pending = watch != null && st?.started_at !== watch;

  const start = async (e: FormEvent) => {
    e.preventDefault();
    if (recording || pending || busy) return;
    const secs = parseSeconds(seconds);
    if (secs == null) {
      setSecondsErr(true);
      return;
    }
    setBusy("start");
    setMsg(null);
    try {
      const r = await api<{ ok: boolean; file: string; status: RecordStatus }>("/api/record/start", {
        method: "POST",
        body: { ip: ip.trim(), folder: folder.trim(), label: label.trim(), seconds: secs },
      });
      setWatch(r.status?.started_at ?? null);
      setMsg({ kind: "info", text: `Đang kết nối camera và quay vào ${r.file}…` });
      setListFolder(folder.trim());
      refresh();
      refreshStatus();
    } catch (err) {
      setMsg(errorMsg(err));
    } finally {
      setBusy(null);
    }
  };

  const stop = async () => {
    setBusy("stop");
    try {
      await api("/api/record/stop", { method: "POST" });
      setMsg({ kind: "info", text: "Đang dừng và lưu file…" });
      refresh();
      refreshStatus();
    } catch (err) {
      setMsg(errorMsg(err));
    } finally {
      setBusy(null);
    }
  };

  const locked = recording || pending;

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Quay video" description="Ghi hình gốc từ camera vào một thư mục trong DATA/ để làm dữ liệu thử." />
      <div className="grid gap-4 md:gap-5 lg:grid-cols-[minmax(0,1fr)_360px] lg:grid-rows-[auto_1fr] lg:items-start">
        <RecordPreview st={st} className="min-w-0 lg:col-start-1 lg:row-start-1" />

        <form
          onSubmit={start}
          noValidate
          autoComplete="off"
          aria-label="Cấu hình quay"
          className={`${FORM_CARD} lg:col-start-2 lg:row-span-2 lg:row-start-1`}
        >
          <div className={FORM_BODY}>
            <p className="text-sm text-muted">
              Chỉ ghi hình gốc từ camera vào thư mục: <strong className="font-semibold text-ink">không</strong> chạy phát
              hiện lửa, không gửi Telegram, không lưu vào Lịch sử.
            </p>
            <div>
              <label htmlFor="rec-ip" className={LABEL}>Địa chỉ IP camera</label>
              <input id="rec-ip" type="text" inputMode="decimal" placeholder="192.168.1.11" value={ip}
                onChange={(e) => setIp(e.target.value)} disabled={locked} className={`${FIELD} tnum`} />
            </div>
            <div>
              <label htmlFor="rec-folder" className={LABEL}>
                Thư mục lưu (trong <code className="font-mono text-[13px]">DATA/</code>)
              </label>
              <input id="rec-folder" type="text" value={folder} onChange={(e) => setFolder(e.target.value)}
                onBlur={() => setListFolder(folder.trim())} disabled={locked} className={`${FIELD} font-mono text-[13px]`} />
            </div>
            <div>
              <label htmlFor="rec-label" className={LABEL}>Tên cảnh (đầu tên file)</label>
              <input id="rec-label" type="text" placeholder="den_dau_dat_yen_IR" maxLength={60} value={label}
                onChange={(e) => setLabel(e.target.value)} disabled={locked} className={FIELD} />
            </div>
            <div>
              <label htmlFor="rec-seconds" className={LABEL}>Thời lượng (giây, 0 = đến khi bấm Dừng)</label>
              <input id="rec-seconds" type="number" min={0} max={MAX_SECONDS} step={10} value={seconds}
                aria-invalid={secondsErr ? true : undefined} aria-describedby={secondsErr ? "rec-seconds-err" : undefined}
                onChange={(e) => {
                  setSeconds(e.target.value);
                  setSecondsErr(false);
                }}
                disabled={locked} className={`${FIELD} tnum`} />
              {/* A form error: ink + icon, never the Danger red (that colour means fire). */}
              {secondsErr && (
                <p id="rec-seconds-err" className="mt-1.5 flex gap-1.5 text-xs font-medium text-ink">
                  <OctagonX size={14} aria-hidden="true" className="mt-px shrink-0" />
                  {SECONDS_ERR}
                </p>
              )}
            </div>
          </div>
          <div className={FORM_FOOTER}>
            {recording ? (
              <button type="button" onClick={stop} disabled={busy !== null} className={`${BTN_DANGER_LG} w-full`}>
                <Square size={18} aria-hidden="true" />
                {busy === "stop" ? "Đang dừng…" : "Dừng quay"}
              </button>
            ) : (
              <button type="submit" disabled={busy !== null || pending} className={`${BTN_PRIMARY_LG} w-full`}>
                <Video size={18} aria-hidden="true" />
                {busy === "start" ? "Đang bắt đầu…" : "Bắt đầu quay"}
              </button>
            )}
            <InlineMessage msg={msg} />
          </div>
        </form>

        <RecordFiles data={data} error={error?.message ?? null} onRetry={refresh} className="min-w-0 lg:col-start-1 lg:row-start-2" />
      </div>
    </div>
  );
}
