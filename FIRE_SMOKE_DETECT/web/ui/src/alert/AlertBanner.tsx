import { ShieldCheck } from "lucide-react";
import type { Status } from "../api/types";
import { fmtT } from "../format";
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

/** Danger held by the latch while the camera no longer sees fire: how long it has been clear, and what to do. */
const latchDetail = (clearFor: number | null | undefined) =>
  clearFor == null
    ? "Chờ người kiểm tra hiện trường và xác nhận an toàn."
    : `Không còn thấy lửa/khói ${fmtT(clearFor)}. Kiểm tra hiện trường rồi bấm xác nhận.`;

/**
 * The big current-level block for Live / Video test. First level is the headline; system states ride along.
 * Only the level line is a live region: the details (worker message, reason, clear time) change every second
 * and must not make screen readers re-announce the block.
 */
export function AlertBanner({ status, offline, onAck, acking }: Props) {
  const levels = displayLevels(status, { offline });
  if (levels.length === 0) return null;
  const [top, ...rest] = levels;
  const s = levelStyle(top);
  const Icon = s.icon;
  const tone = BLOCK[s.tone];
  const urgent = top === "danger" || top === "suspicious";
  const latched = isLatchedNote(status);
  // As the old UI: the worker's own message (connecting, camera lost, retry in N s) comes first; then the latch
  // note, else the decision reason.
  const message = status?.message || null;
  const details = [message, latched ? latchDetail(status?.clear_for_sec) : message ? null : status?.reason || null]
    .filter((d): d is string => !!d);
  const ack = canAck(status);

  return (
    <section
      className={`flex flex-wrap items-center gap-x-6 gap-y-3 rounded-2xl border px-4 py-3.5 md:px-6 md:py-5 ${tone.box} ${
        s.tone !== "neutral" ? "" : s.dashed ? "border-dashed border-neutral" : "border-line"
      }`}
    >
      <div className="flex min-w-[min(100%,15rem)] flex-1 items-start gap-3">
        <Icon size={26} strokeWidth={2} aria-hidden="true" className="mt-0.5 shrink-0" />
        <div className="min-w-0">
          <p role={urgent ? "alert" : "status"} className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <span className="text-[22px] leading-7 font-[650]">
              {s.label}
              {latched && <span className="text-base font-medium"> (đã chốt)</span>}
            </span>
            {rest.map((k) => <LevelPill key={k} level={k} size="sm" />)}
          </p>
          {details.map((d) => (
            <p key={d} data-detail className={`mt-1 text-sm ${tone.detail}`}>{d}</p>
          ))}
        </div>
      </div>
      {ack && (
        <button
          type="button"
          onClick={onAck}
          disabled={acking}
          className={`inline-flex h-12 shrink-0 items-center justify-center gap-2 rounded-xl px-5 text-base font-semibold active:brightness-90 max-sm:w-full disabled:cursor-not-allowed disabled:opacity-55 ${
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
