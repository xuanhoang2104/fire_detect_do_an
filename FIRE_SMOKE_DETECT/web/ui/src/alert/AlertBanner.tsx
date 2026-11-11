import { ShieldCheck } from "lucide-react";
import type { Status } from "../api/types";
import { LevelPill } from "./LevelPill";
import { canAck, displayLevels, isLatchedNote, levelStyle } from "./levels";

const BLOCK = {
  danger: { box: "bg-danger-solid border-danger-solid text-white", detail: "text-white" },
  warn: { box: "bg-warn-soft border-warn text-warn-ink", detail: "text-warn-ink" },
  safe: { box: "bg-safe-soft border-safe-soft text-safe", detail: "text-ink" },
  neutral: { box: "bg-sunken text-muted", detail: "text-muted" },
} as const;

interface Props {
  status: Status | null;
  offline: boolean;
  onAck: () => void;
  acking: boolean;
}

/** The big current-level block for Live / Video test. First level is the headline; system states ride along. */
export function AlertBanner({ status, offline, onAck, acking }: Props) {
  const levels = displayLevels(status, { offline });
  if (levels.length === 0) return null;
  const [top, ...rest] = levels;
  const s = levelStyle(top);
  const Icon = s.icon;
  const tone = BLOCK[s.tone];
  const urgent = top === "danger" || top === "suspicious";
  const detail = isLatchedNote(status) ? "Đã chốt — chờ người xác nhận an toàn" : status?.reason || status?.message;
  const ack = canAck(status);

  return (
    <section
      role={urgent ? "alert" : "status"}
      className={`flex flex-wrap items-center gap-x-6 gap-y-3 rounded-lg border px-4 py-3 md:px-5 md:py-4 ${tone.box} ${
        s.tone !== "neutral" ? "" : s.dashed ? "border-dashed border-neutral" : "border-line"
      }`}
    >
      <div className="flex min-w-0 flex-1 items-start gap-3">
        <Icon size={26} strokeWidth={2} aria-hidden="true" className="mt-0.5 shrink-0" />
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <span className="text-[22px] leading-7 font-[650]">{s.label}</span>
            {rest.map((k) => <LevelPill key={k} level={k} size="sm" />)}
          </p>
          {detail && <p className={`mt-1 text-sm ${tone.detail}`}>{detail}</p>}
        </div>
      </div>
      {ack && (
        <button
          type="button"
          onClick={onAck}
          disabled={acking}
          className={`inline-flex h-11 shrink-0 items-center gap-2 rounded-md px-4 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-55 ${
            s.solid
              ? "bg-white text-danger-solid hover:bg-white/90 focus-visible:outline-white"
              : "bg-brand text-brand-ink hover:brightness-95"
          }`}
        >
          <ShieldCheck size={18} aria-hidden="true" />
          {acking ? "Đang gửi…" : "Đã kiểm tra — an toàn"}
        </button>
      )}
    </section>
  );
}
