import { useEffect, useState, type ReactNode } from "react";
import { ImageOff, VideoOff } from "lucide-react";
import { EmptyState } from "./EmptyState";

const RETRY_MS = 2000;

interface Props {
  /** MJPEG (or any image) URL; null → empty state. */
  src: string | null;
  /** Accessible name of the image. */
  label: string;
  /** Corner chips drawn by the view (IP, elapsed time, "● Trực tiếp"). */
  overlay?: ReactNode;
  /** Second line of the empty state, e.g. what starts the stream. */
  emptyHint?: string;
}

const withBuster = (src: string, n: number) => (n ? `${src}${src.includes("?") ? "&" : "?"}r=${n}` : src);

/** Live picture in a fixed 16:9 frame. A broken stream says so and reconnects every 2 s by itself. */
export function Viewer({ src, label, overlay, emptyHint }: Props) {
  return (
    <div className="relative aspect-video w-full overflow-hidden rounded-lg border border-line bg-sunken">
      {src ? (
        // New src → fresh retry state.
        <Stream key={src} src={src} label={label} />
      ) : (
        <div className="absolute inset-0 flex items-center justify-center">
          <EmptyState icon={VideoOff} title="Chưa có hình" hint={emptyHint} />
        </div>
      )}
      {overlay && (
        <div className="pointer-events-none absolute inset-x-0 top-0 flex flex-wrap items-start gap-2 p-2 md:p-3">
          {overlay}
        </div>
      )}
    </div>
  );
}

function Stream({ src, label }: { src: string; label: string }) {
  const [retry, setRetry] = useState(0);
  const [lost, setLost] = useState(false);

  // While lost, bump the cache-buster every RETRY_MS until a frame loads.
  useEffect(() => {
    if (!lost) return;
    const id = setTimeout(() => setRetry((n) => n + 1), RETRY_MS);
    return () => clearTimeout(id);
  }, [lost, retry]);

  return (
    <>
      <img
        src={withBuster(src, retry)}
        alt={label}
        onError={() => setLost(true)}
        onLoad={() => setLost(false)}
        className={`absolute inset-0 size-full object-contain ${lost ? "invisible" : ""}`}
      />
      <div role="status" className="pointer-events-none absolute inset-0 flex items-center justify-center p-4">
        {lost && (
          <p className="flex items-center gap-2 rounded-md border border-dashed border-neutral bg-surface px-3 py-2 text-sm text-ink">
            <ImageOff size={16} aria-hidden="true" className="shrink-0 text-muted" />
            Mất hình — đang thử lại
          </p>
        )}
      </div>
    </>
  );
}
