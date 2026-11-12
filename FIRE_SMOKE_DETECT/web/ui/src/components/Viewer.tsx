import { useEffect, useRef, useState, type ReactNode } from "react";
import { ImageOff, VideoOff } from "lucide-react";
import { EmptyState } from "./EmptyState";

/** Retry after 2 s, then 4, 8, capped at 10 s; reset by a loaded frame. */
const RETRY_MS = 2000;
const RETRY_MAX_MS = 10000;

interface Props {
  /** MJPEG (or any image) URL; null → empty state. */
  src: string | null;
  /** Accessible name of the image. */
  label: string;
  /** Corner chips drawn by the view (IP, elapsed time, "● Trực tiếp"). */
  overlay?: ReactNode;
  /** Second line of the empty state, e.g. what starts the stream. */
  emptyHint?: string;
  /** Frame shape: a card of its own by default; a view that wraps it in a card passes a plain radius. */
  frameClass?: string;
}

const withBuster = (src: string, n: number) => (n ? `${src}${src.includes("?") ? "&" : "?"}r=${n}` : src);

/** Live picture in a fixed 16:9 frame. A broken stream says so and reconnects by itself (2 s, backing off to 10 s). */
export function Viewer({ src, label, overlay, emptyHint, frameClass = "rounded-2xl shadow-card" }: Props) {
  return (
    <div className={`relative aspect-video w-full overflow-hidden bg-sunken ${frameClass}`}>
      {src ? (
        // New src → fresh retry state.
        <Stream key={src} src={src} label={label} />
      ) : (
        <div className="absolute inset-0 flex items-center justify-center">
          <EmptyState icon={VideoOff} title="Chưa có hình" hint={emptyHint} />
        </div>
      )}
      {overlay && (
        <div className="pointer-events-none absolute inset-x-0 top-0 flex flex-wrap items-start gap-2 p-3 md:p-4">
          {overlay}
        </div>
      )}
    </div>
  );
}

function Stream({ src, label }: { src: string; label: string }) {
  const [retry, setRetry] = useState(0);
  const [lost, setLost] = useState(false);
  const fails = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Unmount (or a new src, which remounts) cancels a scheduled retry.
  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
  }, []);

  // Exactly one retry per failed request: src only changes after an error, never while a request is pending.
  const onError = () => {
    setLost(true);
    if (timer.current) return;
    const delay = Math.min(RETRY_MS * 2 ** fails.current, RETRY_MAX_MS);
    fails.current += 1;
    timer.current = setTimeout(() => {
      timer.current = null;
      setRetry((n) => n + 1);
    }, delay);
  };
  const onLoad = () => {
    fails.current = 0;
    setLost(false);
  };

  return (
    <>
      <img
        src={withBuster(src, retry)}
        alt={label}
        onError={onError}
        onLoad={onLoad}
        className={`absolute inset-0 size-full object-contain ${lost ? "invisible" : ""}`}
      />
      <div role="status" className="pointer-events-none absolute inset-0 flex items-center justify-center p-4">
        {lost && (
          <p className="flex items-center gap-2 rounded-lg border border-dashed border-neutral bg-surface px-3 py-2 text-sm text-ink">
            <ImageOff size={16} aria-hidden="true" className="shrink-0 text-muted" />
            Mất hình, đang thử lại
          </p>
        )}
      </div>
    </>
  );
}
