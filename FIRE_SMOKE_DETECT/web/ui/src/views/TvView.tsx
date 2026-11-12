import { useEffect, useState } from "react";
import { ArrowLeft, Clock, ShieldCheck, TriangleAlert, VideoOff } from "lucide-react";
import { displayLevels, isLatchedNote, levelStyle } from "../alert/levels";
import { LevelPill } from "../alert/LevelPill";
import { Viewer } from "../components/Viewer";
import type { ViewProps } from "./types";

function formatClock() {
  const d = new Date();
  return d.toTimeString().split(" ")[0];
}

export function TvView({ statusResp, offline }: ViewProps) {
  const [timeStr, setTimeStr] = useState(formatClock);

  useEffect(() => {
    const timer = setInterval(() => setTimeStr(formatClock()), 1000);
    return () => clearInterval(timer);
  }, []);

  const exit = () => {
    try {
      if (document.fullscreenElement) {
        void document.exitFullscreen().catch(() => {});
      }
    } catch {
      // ignore
    }
    location.hash = "#/live";
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        exit();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const active = statusResp?.active ?? null;
  const isLive = active?.kind === "live";
  const st = statusResp?.status ?? null;
  const live = isLive && st?.run_id === active.id ? st : null;
  const liveId = isLive ? active.id : null;

  if (!isLive || !liveId) {
    return (
      <div className="flex min-h-dvh flex-col items-center justify-center bg-[#0B0F12] p-6 text-white">
        <div className="flex max-w-md flex-col items-center gap-4 text-center">
          <span className="flex size-16 items-center justify-center rounded-2xl bg-white/10 text-white">
            <VideoOff size={32} aria-hidden="true" />
          </span>
          <h1 className="text-2xl font-bold">Không có phiên giám sát nào đang chạy</h1>
          <p className="text-sm text-gray-400">
            Chế độ trình chiếu toàn màn hình yêu cầu một phiên giám sát camera trực tiếp đang hoạt động.
          </p>
          <a
            href="#/live"
            className="mt-2 inline-flex h-11 items-center gap-2 rounded-xl bg-brand px-5 text-sm font-semibold text-brand-ink transition-transform hover:scale-105"
          >
            <ArrowLeft size={18} aria-hidden="true" />
            Quay lại Giám sát
          </a>
        </div>
      </div>
    );
  }

  const levels = displayLevels(live, { offline });
  const [topLevel, ...otherLevels] = levels;
  const s = topLevel ? levelStyle(topLevel) : null;
  const isDanger = topLevel === "danger";

  return (
    <div className="flex min-h-dvh flex-col bg-[#0B0F12] p-4 text-white md:p-6">
      {/* Top Bar: Title, Clock & Controls */}
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-4">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-xl bg-brand text-brand-ink font-bold">
            FW
          </span>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white md:text-xl">
              FireWatch · Trình chiếu giám sát
            </h1>
            <p className="text-xs text-gray-400">
              Phiên #{liveId} · {active?.source ?? "Camera"}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2 rounded-xl bg-white/5 px-3 py-1.5 font-mono text-sm tracking-wider text-gray-200">
            <Clock size={16} className="text-brand" aria-hidden="true" />
            <span className="tnum font-semibold">{timeStr}</span>
          </div>

          <button
            type="button"
            onClick={exit}
            aria-label="Thoát trình chiếu"
            className="inline-flex h-10 items-center gap-2 rounded-xl bg-white/10 px-4 text-sm font-medium text-white transition-colors hover:bg-white/20"
          >
            <ArrowLeft size={16} aria-hidden="true" />
            Thoát
          </button>
        </div>
      </header>

      {/* Main Screen: Video Stage + Massive Status Banner */}
      <main className="mt-4 flex flex-1 flex-col gap-4 lg:grid lg:grid-cols-4">
        {/* Giant Camera View (3 cols on lg) */}
        <div className="flex min-w-0 flex-1 flex-col lg:col-span-3">
          <Viewer
            src={`/api/stream.mjpg?run=${liveId}`}
            label="Trình chiếu camera giám sát"
            frameClass="rounded-2xl shadow-2xl h-full min-h-[400px] border border-white/10"
          />
        </div>

        {/* Tactical Status Panel (1 col on lg) */}
        <aside className="flex flex-col gap-4 lg:col-span-1">
          {/* Main Status Hero */}
          <div
            className={`flex flex-col gap-3 rounded-2xl p-6 shadow-xl ${
              isDanger
                ? "bg-danger-solid text-white"
                : s?.tone === "warn"
                  ? "bg-warn-soft text-warn-ink ring-2 ring-warn"
                  : "bg-safe-soft text-safe"
            }`}
          >
            <span className="text-xs font-semibold uppercase tracking-wider opacity-80">
              Mức cảnh báo hiện tại
            </span>
            <div className="flex items-center gap-3">
              {isDanger ? (
                <TriangleAlert size={36} className="shrink-0 animate-bounce" aria-hidden="true" />
              ) : (
                <ShieldCheck size={36} className="shrink-0" aria-hidden="true" />
              )}
              <h2 className="text-3xl font-black tracking-tight">
                {s ? s.label : "An toàn"}
              </h2>
            </div>
            {isLatchedNote(live) && (
              <span className="w-fit rounded-md bg-black/20 px-2 py-0.5 text-xs font-semibold">
                (Đã chốt)
              </span>
            )}
            {otherLevels.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {otherLevels.map((lvl) => (
                  <LevelPill key={lvl} level={lvl} size="sm" />
                ))}
              </div>
            )}
            <p className="mt-2 text-sm font-medium leading-relaxed">
              {live?.message || live?.reason || "Không phát hiện dấu hiệu cháy hoặc khói bất thường."}
            </p>
          </div>

          {/* Quick Telemetry Box */}
          <div className="flex flex-col gap-3 rounded-2xl border border-white/10 bg-white/5 p-5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-gray-400">
              Thông số trực tiếp
            </h3>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <span className="text-xs text-gray-400">Tốc độ khung</span>
                <p className="tnum font-mono text-lg font-bold text-white">
                  {live?.fps != null ? live.fps.toFixed(1) : "–"} fps
                </p>
              </div>
              <div>
                <span className="text-xs text-gray-400">Độ trễ trung bình</span>
                <p className="tnum font-mono text-lg font-bold text-white">
                  {live?.mean_latency_ms != null ? `${live.mean_latency_ms.toFixed(1)} ms` : "–"}
                </p>
              </div>
              <div>
                <span className="text-xs text-gray-400">Tỉ lệ Lửa</span>
                <p className="tnum font-mono text-lg font-bold text-danger">
                  {live?.fire_ratio != null ? `${Math.round(live.fire_ratio * 100)}%` : "–"}
                </p>
              </div>
              <div>
                <span className="text-xs text-gray-400">Tỉ lệ Khói</span>
                <p className="tnum font-mono text-lg font-bold text-gray-300">
                  {live?.smoke_ratio != null ? `${Math.round(live.smoke_ratio * 100)}%` : "–"}
                </p>
              </div>
            </div>
          </div>
        </aside>
      </main>
    </div>
  );
}
