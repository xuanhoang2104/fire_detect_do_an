import { useState } from "react";
import { Camera, ExternalLink, ImageOff, Images, UserCheck } from "lucide-react";
import type { RunEvent } from "../api/types";
import { LevelPill } from "../alert/LevelPill";
import type { LevelKey } from "../alert/levels";
import { fmtDateTime, fmtNum, fmtPct, fmtT } from "../format";
import { Dialog } from "./ConfirmDialog";
import { EmptyState } from "./EmptyState";
import { BTN_SECONDARY } from "./ui";

const LEVEL_KEYS: readonly string[] = ["safe", "suspicious", "danger", "camera_lost"] satisfies LevelKey[];
/** Non-level events: neutral chips, never an alert colour. */
const OTHER = { camera_ip: { label: "Đổi IP camera", icon: Camera }, ack: { label: "Đã xác nhận", icon: UserCheck } } as const;

const enc = (p: string) => p.split("/").map(encodeURIComponent).join("/");
/** Same URL as the legacy UI: `/api/files/${rel_dir}/${snapshot_path}`, each segment URL-encoded. */
const fileUrl = (relDir: string, path: string) => `/api/files/${enc(relDir)}/${enc(path)}`;

function EventLevel({ level }: { level: string }) {
  if (LEVEL_KEYS.includes(level)) return <LevelPill level={level as LevelKey} size="sm" />;
  const o = OTHER[level as keyof typeof OTHER];
  const Icon = o?.icon;
  return (
    <span className="inline-flex h-6 shrink-0 items-center gap-1 rounded-full border border-line bg-sunken px-2 text-xs font-medium whitespace-nowrap text-muted">
      {Icon && <Icon size={14} aria-hidden="true" />}
      {o?.label ?? level}
    </span>
  );
}

const noteOf = (e: RunEvent) =>
  e.note || `lửa ${fmtPct(e.fire_ratio)} · khói ${fmtPct(e.smoke_ratio)} · conf ${fmtNum(e.max_conf, 2)}`;

/** An event of one run, or (from /api/events) of any run, carrying its own snapshot folder. */
type GridEvent = RunEvent & { rel_dir?: string | null };

interface Props {
  events: GridEvent[];
  /** RunDetail.rel_dir; null (out_dir outside the served root) → no images. An event's own rel_dir wins. */
  relDir: string | null;
  /** Label events by wall-clock time (events across runs) instead of video time. */
  clock?: boolean;
}

/** Events as a grid: snapshot (opens large), level, video time and note. Items are open tiles, not cards. */
export function EventGrid({ events, relDir, clock = false }: Props) {
  const [open, setOpen] = useState<GridEvent | null>(null);
  if (events.length === 0) {
    return <EmptyState icon={Images} title="Chưa có sự kiện" hint="Mỗi lần mức cảnh báo thay đổi sẽ được ghi lại kèm ảnh." />;
  }
  const src = (e: GridEvent) => {
    const dir = e.rel_dir !== undefined ? e.rel_dir : relDir;
    return dir && e.snapshot_path ? fileUrl(dir, e.snapshot_path) : null;
  };
  const when = (e: GridEvent) => (clock ? fmtDateTime(e.ts) : fmtT(e.t_video));
  const big = open && src(open);

  return (
    <>
      <ul className="grid grid-cols-2 gap-x-3 gap-y-4 sm:grid-cols-3 lg:grid-cols-4">
        {events.map((e) => {
          const url = src(e);
          const t = when(e);
          return (
            <li key={e.id} className="min-w-0">
              {url ? (
                <button
                  type="button"
                  onClick={() => setOpen(e)}
                  aria-label={`Xem ảnh lớn lúc ${t}`}
                  className="block aspect-video w-full overflow-hidden rounded-lg bg-sunken transition-opacity duration-150 hover:opacity-90"
                >
                  <img src={url} alt={`Ảnh lúc ${t}`} loading="lazy" className="size-full object-cover" />
                </button>
              ) : (
                <div className="flex aspect-video w-full items-center justify-center rounded-lg bg-sunken text-muted">
                  <ImageOff size={18} aria-hidden="true" />
                  <span className="sr-only">Không có ảnh</span>
                </div>
              )}
              <div className="mt-2 flex flex-col items-start gap-1">
                <EventLevel level={e.level} />
                <p className="tnum text-sm text-ink">{t}</p>
              </div>
              <p className="mt-1 text-xs break-words text-muted">{noteOf(e)}</p>
            </li>
          );
        })}
      </ul>

      <Dialog
        open={!!big}
        title={open ? `Sự kiện lúc ${when(open)}` : ""}
        onClose={() => setOpen(null)}
        size="lg"
        footer={
          big && (
            <a href={big} target="_blank" rel="noopener" className={BTN_SECONDARY}>
              <ExternalLink size={16} aria-hidden="true" />
              Mở ảnh gốc
            </a>
          )
        }
      >
        {open && big && (
          <div className="flex flex-col gap-3">
            <img src={big} alt={`Ảnh lúc ${when(open)}`} className="max-h-[60dvh] w-full rounded-md bg-sunken object-contain" />
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <EventLevel level={open.level} />
              <span className="text-sm text-muted">{noteOf(open)}</span>
            </div>
          </div>
        )}
      </Dialog>
    </>
  );
}
