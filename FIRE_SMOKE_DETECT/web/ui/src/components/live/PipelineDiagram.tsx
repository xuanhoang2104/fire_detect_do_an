import { Cctv, Cpu, Layers, Scan, Shield } from "lucide-react";
import type { FrameInfo } from "../../api/types";
import { LevelPill } from "../../alert/LevelPill";
import type { LevelKey } from "../../alert/levels";
import { fmtPct } from "../../format";

interface Props {
  frame: FrameInfo | null;
  yoloRatio?: number | null;
  level?: LevelKey | null;
}

export function PipelineDiagram({ frame, yoloRatio, level }: Props) {
  const hasFrame = frame !== null;
  const isGate = Boolean(frame?.gate);
  const isTier2 = Boolean(frame && frame.tier2_ms > 0);

  const totalMs = frame ? frame.tier0_ms + frame.tier1_ms + frame.tier2_ms : null;

  return (
    <div className="flex flex-col gap-4">
      {/* 5-Node Pipeline Flow */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5 sm:gap-2">
        {/* Node 1: Camera */}
        <div
          data-testid="node-camera"
          data-active={hasFrame}
          className={`flex flex-col justify-between rounded-xl border p-3 transition-colors duration-150 ${
            hasFrame ? "border-brand-strong bg-brand-soft text-ink ring-1 ring-brand-strong/30" : "border-line bg-sunken text-muted"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold">Camera</span>
            <Cctv size={16} className={hasFrame ? "text-brand-strong" : "text-muted"} aria-hidden="true" />
          </div>
          <p className="mt-2 text-[11px] text-muted">Đầu vào video</p>
        </div>

        {/* Node 2: Tier 0 Gate */}
        <div
          data-testid="node-tier0"
          data-active={hasFrame}
          className={`flex flex-col justify-between rounded-xl border p-3 transition-colors duration-150 ${
            hasFrame ? "border-brand-strong bg-brand-soft text-ink ring-1 ring-brand-strong/30" : "border-line bg-sunken text-muted"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold">Tier 0</span>
            <Layers size={16} className={hasFrame ? "text-brand-strong" : "text-muted"} aria-hidden="true" />
          </div>
          <p className="tnum mt-2 text-xs font-medium text-ink">
            {frame ? `${frame.tier0_ms.toFixed(1)} ms` : "–"}
          </p>
          <p className="text-[10px] text-muted">Lọc chuyển động</p>
        </div>

        {/* Node 3: YOLO Detector */}
        <div
          data-testid="node-yolo"
          data-active={isGate}
          className={`flex flex-col justify-between rounded-xl border p-3 transition-colors duration-150 ${
            isGate ? "border-brand-strong bg-brand-soft text-ink ring-1 ring-brand-strong/30" : "border-line bg-sunken text-muted opacity-75"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold">YOLO</span>
            <Scan size={16} className={isGate ? "text-brand-strong" : "text-muted"} aria-hidden="true" />
          </div>
          <p className="tnum mt-2 text-xs font-medium text-ink">
            {frame && isGate ? `${frame.n_det} box · ${frame.tier1_ms.toFixed(1)} ms` : isGate ? "–" : "Bỏ qua"}
          </p>
          <p className="text-[10px] text-muted">Phát hiện cục bộ</p>
        </div>

        {/* Node 4: Tier 2 Spatio-Temporal */}
        <div
          data-testid="node-tier2"
          data-active={isTier2}
          className={`flex flex-col justify-between rounded-xl border p-3 transition-colors duration-150 ${
            isTier2 ? "border-brand-strong bg-brand-soft text-ink ring-1 ring-brand-strong/30" : "border-line bg-sunken text-muted opacity-75"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold">Tier 2</span>
            <Cpu size={16} className={isTier2 ? "text-brand-strong" : "text-muted"} aria-hidden="true" />
          </div>
          <p className="tnum mt-2 text-xs font-medium text-ink">
            {frame && isTier2 ? `${frame.tier2_ms.toFixed(1)} ms` : isTier2 ? "–" : "Bỏ qua"}
          </p>
          <p className="text-[10px] text-muted">Không-thời gian</p>
        </div>

        {/* Node 5: Decision Logic */}
        <div
          data-testid="node-decision"
          data-active={hasFrame}
          className={`col-span-2 flex flex-col justify-between rounded-xl border p-3 sm:col-span-1 transition-colors duration-150 ${
            hasFrame ? "border-brand-strong bg-brand-soft text-ink ring-1 ring-brand-strong/30" : "border-line bg-sunken text-muted"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold">Quyết định</span>
            <Shield size={16} className={hasFrame ? "text-brand-strong" : "text-muted"} aria-hidden="true" />
          </div>
          <div className="mt-2">
            {level ? <LevelPill level={level} size="sm" /> : <span className="text-xs text-muted">–</span>}
          </div>
        </div>
      </div>

      {/* Telemetry Summary Footer */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3 text-xs text-muted">
        <div className="flex items-center gap-4">
          <span>
            Khung chạy YOLO:{" "}
            <span className="tnum font-medium text-ink">
              {yoloRatio != null ? fmtPct(yoloRatio) : "–"}
            </span>
          </span>
          <span>
            Độ trễ khung:{" "}
            <span className="tnum font-medium text-ink">
              {totalMs != null ? `${totalMs.toFixed(1)} ms` : "–"}
            </span>
          </span>
        </div>
        {!hasFrame && (
          <span className="inline-flex items-center rounded-md bg-sunken px-2 py-0.5 text-xs text-muted">
            Chưa có khung hình
          </span>
        )}
      </div>
    </div>
  );
}
