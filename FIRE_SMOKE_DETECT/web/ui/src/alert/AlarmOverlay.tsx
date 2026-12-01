import { useEffect, useRef } from "react";
import { CheckCheck, Flame, Minimize2 } from "lucide-react";
import type { Status } from "../api/types";
import { displayLevels, isLatchedNote } from "./levels";
import { LevelPill } from "./LevelPill";
import { Viewer } from "../components/Viewer";
import { BTN_SECONDARY } from "../components/ui";

interface Props {
  status: Status | null;
  open: boolean;
  onAck: () => void;
  onMinimize: () => void;
  acking?: boolean;
  offline?: boolean;
}

export function AlarmOverlay({ status, open, onAck, onMinimize, acking = false, offline = false }: Props) {
  const ackBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    ackBtnRef.current?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onMinimize();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onMinimize]);

  if (!open || !status) return null;

  const extraLevels = displayLevels(status, { offline }).slice(1);
  const detailText = status.message || status.reason || "Phát hiện nguy cơ cháy nổ từ camera giám sát.";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="alarm-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-sm"
    >
      <div className="flex w-full max-w-2xl flex-col gap-5 rounded-2xl bg-surface p-5 shadow-2xl md:p-7">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-line pb-4">
          <div className="flex items-center gap-3">
            <span className="flex size-11 items-center justify-center rounded-xl bg-danger-solid text-white shadow-md">
              <Flame size={24} aria-hidden="true" />
            </span>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 id="alarm-dialog-title" className="text-xl font-bold text-danger-solid md:text-2xl">
                  Nguy hiểm
                </h2>
                {isLatchedNote(status) && (
                  <span className="rounded-md bg-danger-soft px-2 py-0.5 text-xs font-semibold text-danger">
                    (đã chốt)
                  </span>
                )}
                {extraLevels.map((lvl) => (
                  <LevelPill key={lvl} level={lvl} size="sm" />
                ))}
              </div>
              <p className="mt-1 text-sm font-medium text-ink">{detailText}</p>
            </div>
          </div>

          <button
            type="button"
            onClick={onMinimize}
            aria-label="Thu nhỏ cảnh báo"
            className="rounded-lg p-2 text-muted transition-colors hover:bg-sunken hover:text-ink"
          >
            <Minimize2 size={20} aria-hidden="true" />
          </button>
        </div>

        {/* Video stream */}
        <div className="w-full">
          <Viewer
            src={`/api/stream.mjpg?run=${status.run_id}`}
            label="Hình báo động trực tiếp"
            frameClass="rounded-xl shadow-inner max-h-[360px]"
          />
        </div>

        {/* Action buttons */}
        <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onMinimize}
            className={BTN_SECONDARY}
          >
            Thu nhỏ
          </button>
          <button
            ref={ackBtnRef}
            type="button"
            disabled={acking}
            onClick={onAck}
            className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-danger-solid px-5 text-sm font-semibold text-white shadow-md transition-colors hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-55 md:h-10"
          >
            <CheckCheck size={18} aria-hidden="true" />
            {acking ? "Đang xác nhận…" : "Đã kiểm tra — an toàn"}
          </button>
        </div>
      </div>
    </div>
  );
}

/**
 * Fullscreen pulse red border surrounding the viewport during danger episodes.
 * Non-interactive (pointer-events: none) and respects prefers-reduced-motion.
 */
export function DangerViewportBorder({ active }: { active: boolean }) {
  if (!active) return null;
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-40 border-4 border-danger-solid transition-opacity duration-300 motion-safe:animate-pulse md:border-8"
    />
  );
}
