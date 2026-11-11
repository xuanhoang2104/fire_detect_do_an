import { useEffect, useState } from "react";
import { FolderOpen, OctagonX } from "lucide-react";
import { api } from "../api/client";
import type { VideoItem, VideosResponse } from "../api/types";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { Skeleton } from "../components/Skeleton";
import { BTN_SECONDARY, FIELD, LABEL } from "../components/ui";

export type SourceMode = "list" | "path";

const MODES: { id: SourceMode; label: string }[] = [
  { id: "list", label: "Chọn từ danh sách" },
  { id: "path", label: "Nhập đường dẫn / RTSP" },
];

interface Props {
  mode: SourceMode;
  onMode: (m: SourceMode) => void;
  /** Path of the video picked from /api/videos ("" = none). */
  picked: string;
  onPick: (path: string) => void;
  /** Typed file path or rtsp:// link. */
  path: string;
  onPath: (path: string) => void;
  /** Why Start was refused (empty source); replaces the field's hint. */
  error: string | null;
  disabled: boolean;
}

/** Videos per folder, in the order the server lists them; "." is the project root. */
function byGroup(videos: VideoItem[]): [string, VideoItem[]][] {
  const groups = new Map<string, VideoItem[]>();
  for (const v of videos) groups.set(v.group, [...(groups.get(v.group) ?? []), v]);
  return [...groups];
}

const ERR_ID = "video-source-err";

/**
 * "Nguồn video": a segmented choice between the project's video list and a typed path / RTSP link.
 * Only the chosen source is used (the old UI let a typed path silently override the list).
 */
export function VideoSourceFields({ mode, onMode, picked, onPick, path, onPath, error, disabled }: Props) {
  const [videos, setVideos] = useState<VideoItem[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [load, setLoad] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    api<VideosResponse>("/api/videos", { signal: ctrl.signal })
      .then((r) => {
        setVideos(r.videos ?? []);
        setLoadError(null);
      })
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setLoadError(e instanceof Error ? e.message : String(e));
      });
    return () => ctrl.abort();
  }, [load]);

  // A form error: ink + icon, never the Danger red (that colour means fire).
  const errLine = error && (
    <p id={ERR_ID} className="mt-1.5 flex gap-1.5 text-xs font-medium text-ink">
      <OctagonX size={14} aria-hidden="true" className="mt-px shrink-0" />
      {error}
    </p>
  );

  let field;
  if (mode === "path") {
    field = (
      <div>
        <label htmlFor="video-path" className={LABEL}>Đường dẫn file hoặc link RTSP</label>
        <input
          id="video-path"
          type="text"
          autoComplete="off"
          spellCheck={false}
          placeholder="D:\video\bep.mp4"
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? ERR_ID : "video-path-hint"}
          value={path}
          disabled={disabled}
          onChange={(e) => onPath(e.target.value)}
          className={`${FIELD} font-mono`}
        />
        {errLine || (
          <p id="video-path-hint" className="mt-1.5 text-xs text-muted">
            Đường dẫn tuyệt đối, hoặc tính từ thư mục dự án. Camera: link bắt đầu bằng <code className="font-mono">rtsp://</code>
          </p>
        )}
      </div>
    );
  } else if (loadError) {
    field = (
      <ErrorState
        title="Không tải được danh sách video"
        message={loadError}
        onRetry={() => {
          setLoadError(null);
          setVideos(null);
          setLoad((n) => n + 1);
        }}
      />
    );
  } else if (!videos) {
    field = <Skeleton rows={1} rowClass="h-11 md:h-9" />;
  } else if (videos.length === 0) {
    field = (
      <EmptyState
        icon={FolderOpen}
        title="Chưa có video trong dự án"
        hint="Thêm file .mp4/.avi/.mkv/.mov vào các thư mục video_dirs trong configs/app.yaml, hoặc nhập đường dẫn."
        action={
          <button type="button" onClick={() => onMode("path")} disabled={disabled} className={BTN_SECONDARY}>
            Nhập đường dẫn
          </button>
        }
      />
    );
  } else {
    field = (
      <div>
        <label htmlFor="video-select" className={LABEL}>Video trong dự án</label>
        <select
          id="video-select"
          value={picked}
          disabled={disabled}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? ERR_ID : undefined}
          onChange={(e) => onPick(e.target.value)}
          className={FIELD}
        >
          <option value="">— Chọn video —</option>
          {byGroup(videos).map(([group, items]) => (
            <optgroup key={group} label={group === "." ? "Thư mục gốc" : group}>
              {items.map((v) => (
                <option key={v.path} value={v.path}>{`${v.name} · ${v.size_mb} MB`}</option>
              ))}
            </optgroup>
          ))}
        </select>
        {errLine}
      </div>
    );
  }

  return (
    <section aria-labelledby="video-source-h" className="flex flex-col gap-3">
      <h2 id="video-source-h" className="text-base font-semibold text-ink">Nguồn video</h2>
      <fieldset disabled={disabled} className="min-w-0">
        <legend className="sr-only">Cách chọn nguồn</legend>
        <div className="grid grid-cols-2 gap-0.5 rounded-md border border-line bg-sunken p-0.5">
          {MODES.map((m) => {
            const on = mode === m.id;
            return (
              <label
                key={m.id}
                className={`flex min-h-11 cursor-pointer items-center justify-center rounded-[5px] px-2 py-1 text-center text-sm leading-tight font-medium transition-colors duration-150 has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-55 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-brand-strong md:min-h-8 ${
                  on ? "bg-surface text-ink shadow-xs" : "text-muted hover:text-ink"
                }`}
              >
                <input
                  type="radio"
                  name="video-source-mode"
                  value={m.id}
                  checked={on}
                  onChange={() => onMode(m.id)}
                  className="sr-only"
                />
                {m.label}
              </label>
            );
          })}
        </div>
      </fieldset>
      {field}
      {/* No select on screen (loading, error, empty list): the refusal still needs a place. */}
      {mode === "list" && !(videos?.length && !loadError) && errLine}
    </section>
  );
}
