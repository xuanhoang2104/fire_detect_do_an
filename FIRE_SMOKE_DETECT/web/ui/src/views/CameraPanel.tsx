import { useEffect, useState, type Dispatch, type SetStateAction } from "react";
import { ArrowLeftRight, BadgeCheck, Cable, LoaderCircle, Radar } from "lucide-react";
import { api } from "../api/client";
import type { CameraCandidate, CameraInfo, CameraTestResponse, DiscoverResponse } from "../api/types";
import { errorMsg, InlineMessage, type Msg } from "../components/InlineMessage";
import { BTN_SECONDARY, FIELD, LABEL } from "../components/ui";

interface Props {
  ip: string;
  setIp: Dispatch<SetStateAction<string>>;
  /** Running live session: offers "Chuyển sang IP này". */
  liveRunId: number | null;
  refreshStatus: () => void;
}

const NOT_CONFIGURED = "Chưa cấu hình camera: tạo configs/camera.local.yaml (xem configs/camera.yaml).";
const spin = <LoaderCircle size={16} aria-hidden="true" className="animate-spin" />;

/** Camera IP (prefilled from the saved config), connection test, network discovery and live IP switch. */
export function CameraPanel({ ip, setIp, liveRunId, refreshStatus }: Props) {
  const [busy, setBusy] = useState<"test" | "discover" | "switch" | null>(null);
  const [msg, setMsg] = useState<Msg | null>(null);
  const [suggestDiscover, setSuggestDiscover] = useState(false);
  // The message is a connection test's result: it is about the address that was tested.
  const [fromTest, setFromTest] = useState(false);
  const [cameras, setCameras] = useState<CameraCandidate[] | null>(null);

  const say = (m: Msg | null, suggest = false, test = false) => {
    setMsg(m);
    setSuggestDiscover(suggest);
    setFromTest(test);
  };

  useEffect(() => {
    const ctrl = new AbortController();
    api<CameraInfo>("/api/camera", { signal: ctrl.signal })
      .then((cam) => {
        const saved = cam.ip;
        if (saved) setIp((cur) => cur || saved);
        if (!cam.configured) {
          setMsg({ kind: "error", text: NOT_CONFIGURED });
        }
      })
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setMsg(errorMsg(e));
      });
    return () => ctrl.abort();
  }, [setIp]);

  const target = ip.trim();

  const test = async () => {
    setBusy("test");
    say({ kind: "info", text: `Đang mở thử RTSP ở ${target}…` }, false, true);
    try {
      const r = await api<CameraTestResponse>("/api/camera/test", { method: "POST", body: { ip: target } });
      if (!r.ok) say({ kind: "error", text: `Không mở được camera ở ${target}. Có thể IP đã đổi: thử tự dò camera trong mạng.` }, true, true);
      else if (r.saved) say({ kind: "ok", text: "Đã kết nối và đã lưu IP." }, false, true);
      else say({ kind: "error", text: "Kết nối được, nhưng không lưu được IP vào configs/camera.local.yaml." }, false, true);
      refreshStatus();
    } catch (e) {
      say(errorMsg(e), false, true);
    } finally {
      setBusy(null);
    }
  };

  const discover = async () => {
    setBusy("discover");
    setCameras(null);
    say(null);
    try {
      const found = (await api<DiscoverResponse>("/api/camera/discover", { method: "POST" })).cameras ?? [];
      setCameras(found);
      const ok = found.filter((c) => c.verified).length;
      if (!found.length) say({ kind: "error", text: "Không thấy thiết bị nào giống camera. Camera đã bật và cùng wifi chưa?" });
      else if (ok) say({ kind: "ok", text: `Tìm thấy ${ok} camera mở được bằng mật khẩu đã lưu.` });
      else say({ kind: "error", text: "Có thiết bị mở cổng camera nhưng không mở được RTSP bằng mật khẩu đã lưu." });
      refreshStatus();
    } catch (e) {
      say(errorMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const switchIp = async () => {
    if (liveRunId == null) return;
    setBusy("switch");
    try {
      await api(`/api/runs/${liveRunId}/camera`, { method: "POST", body: { ip: target } });
      say({ kind: "ok", text: "Đã gửi lệnh chuyển camera." });
      refreshStatus();
    } catch (e) {
      say(errorMsg(e));
    } finally {
      setBusy(null);
    }
  };

  const use = (pick: string) => {
    setIp(pick);
    say({ kind: "info", text: `Đã chọn ${pick}.` });
  };

  return (
    <section aria-labelledby="live-camera-h" className="flex flex-col gap-3">
      <h2 id="live-camera-h" className="text-base font-semibold text-ink">Camera</h2>
      <div>
        <label htmlFor="live-ip" className={LABEL}>Địa chỉ IP camera</label>
        <div className="flex gap-2">
          <input
            id="live-ip"
            type="text"
            inputMode="decimal"
            autoComplete="off"
            spellCheck={false}
            placeholder="192.168.1.11"
            aria-describedby="live-ip-hint"
            value={ip}
            onChange={(e) => {
              setIp(e.target.value);
              // A new address: the last test's verdict no longer applies (unless it is still running).
              if (fromTest && busy !== "test") say(null);
            }}
            className={`${FIELD} tnum`}
          />
          <button type="button" onClick={test} disabled={busy !== null} className={BTN_SECONDARY}>
            {busy === "test" ? spin : <Cable size={16} aria-hidden="true" />}
            Kết nối thử
          </button>
        </div>
        <p id="live-ip-hint" className="mt-1.5 text-xs text-muted">
          Mật khẩu camera đọc từ <code className="font-mono">configs/camera.local.yaml</code>, không nhập ở đây.
        </p>
      </div>

      {liveRunId != null && (
        <button type="button" onClick={switchIp} disabled={busy !== null} className={`${BTN_SECONDARY} w-full`}>
          {busy === "switch" ? spin : <ArrowLeftRight size={16} aria-hidden="true" />}
          Chuyển sang IP này
        </button>
      )}
      <button type="button" onClick={discover} disabled={busy !== null} className={`${BTN_SECONDARY} w-full`}>
        {busy === "discover" ? spin : <Radar size={16} aria-hidden="true" />}
        {busy === "discover" ? "Đang dò… có thể mất tới 40 giây" : "Tự dò camera trong mạng"}
      </button>

      <InlineMessage msg={msg}>
        {suggestDiscover && (
          <button type="button" onClick={discover} disabled={busy !== null} className={`${BTN_SECONDARY} mt-2`}>
            <Radar size={16} aria-hidden="true" />
            Tự dò camera
          </button>
        )}
      </InlineMessage>

      {cameras && cameras.length > 0 && (
        <ul aria-label="Camera tìm thấy" className="divide-y divide-line border-y border-line">
          {cameras.map((c) => (
            <li key={c.ip} className="flex items-center gap-3 py-2">
              <div className="min-w-0 flex-1">
                <p className="tnum text-sm font-medium text-ink">{c.ip}</p>
                <p className="flex flex-wrap items-center gap-x-2 text-xs text-muted">
                  <span className="tnum">cổng {c.ports.join(", ")}</span>
                  <span aria-hidden="true">·</span>
                  {c.verified ? (
                    <span className="inline-flex items-center gap-1 text-ink">
                      <BadgeCheck size={14} aria-hidden="true" className="text-muted" />
                      Đã xác minh
                    </span>
                  ) : (
                    <span>Chưa xác minh</span>
                  )}
                </p>
              </div>
              <button type="button" onClick={() => use(c.ip)} aria-label={`Dùng ${c.ip}`} className={BTN_SECONDARY}>
                Dùng
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
