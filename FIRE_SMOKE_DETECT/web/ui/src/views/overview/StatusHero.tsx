import { ArrowRight, BellRing, Cctv, Film, Play } from "lucide-react";
import type { StatusResponse } from "../../api/types";
import { LevelPill } from "../../alert/LevelPill";
import { displayLevels, isLatchedNote, levelStyle, type LevelKey, type LevelStyle } from "../../alert/levels";
import { Skeleton } from "../../components/Skeleton";
import { tabHref } from "../../components/nav";
import { BTN_PRIMARY, BTN_SECONDARY, CARD } from "../../components/ui";
import { fmtAgo } from "../../format";

/** Level-tinted block; Nguy hiểm is the solid red block with white text (as AlertBanner). */
const TONE: Record<LevelStyle["tone"], { box: string; title: string; detail: string }> = {
  danger: { box: "bg-danger-solid text-white [--focus-ring:#fff]", title: "text-white", detail: "text-white" },
  warn: { box: "bg-warn-soft ring-1 ring-warn ring-inset", title: "text-warn-ink", detail: "text-warn-ink" },
  safe: { box: "bg-safe-soft", title: "text-safe", detail: "text-ink" },
  neutral: { box: "bg-sunken", title: "text-ink", detail: "text-muted" },
};
/** Links on the solid red block: white, never the brand colour. */
const ON_SOLID = {
  primary: "inline-flex h-11 items-center gap-2 rounded-lg bg-white px-4 text-sm font-semibold text-danger-solid hover:bg-white/90 md:h-10",
  secondary: "inline-flex h-11 items-center gap-2 rounded-lg border border-white px-4 text-sm font-medium text-white hover:bg-white/10 md:h-10",
};
const KIND = { live: "Giám sát trực tiếp", video: "Kiểm thử video" } as const;

interface Props {
  statusResp: StatusResponse | null;
  offline: boolean;
  /** From the 24 h summary; undefined while it loads or failed. */
  lastAlertTs: number | null | undefined;
  /** Time the summary was fetched (epoch s). */
  at: number | null;
}

function lastAlertText(ts: number | null | undefined, at: number | null) {
  if (ts === null) return "Chưa có cảnh báo trong 24 giờ";
  return `Lần cảnh báo gần nhất: ${ts === undefined || at == null ? "–" : fmtAgo(at - ts)}`;
}

/** Overview's big current-state card: the level of the running session (Nguy hiểm never hidden), last alert, next step. */
export function StatusHero({ statusResp, offline, lastAlertTs, at }: Props) {
  if (!statusResp && !offline) return <Skeleton rows={1} rowClass="h-56" className="lg:col-span-2" />;
  const active = statusResp?.active ?? null;
  const st = statusResp?.status ?? null;
  // /api/status keeps the last status.json after a run ends: only the active run's own status counts.
  const live = active && st?.run_id === active.id ? st : null;
  const levels: LevelKey[] = live
    ? displayLevels(live, { offline })
    : active
      ? ["pending", ...(offline ? (["offline"] as const) : [])]
      : displayLevels(null, { offline });
  const [top, ...rest] = levels;
  const s = top ? levelStyle(top) : null;
  const tone = s ? TONE[s.tone] : { box: CARD, title: "text-ink", detail: "text-muted" };
  const solid = !!s?.solid;
  const Icon = s?.icon ?? Cctv;

  const go = active
    ? [{ href: tabHref(active.kind), label: `Mở ${KIND[active.kind]}`, icon: ArrowRight }]
    : [
        { href: tabHref("live"), label: "Bắt đầu giám sát", icon: Play },
        { href: tabHref("video"), label: "Kiểm thử video", icon: Film },
      ];

  return (
    <section
      aria-labelledby="hero-h"
      className={`flex min-w-0 flex-col gap-5 rounded-2xl p-5 md:p-7 lg:col-span-2 ${tone.box} ${s?.dashed ? "border border-dashed border-neutral" : ""}`}
    >
      <div className="flex flex-col gap-1">
        <h2 id="hero-h" className={`text-sm font-medium ${tone.detail}`}>Trạng thái hiện tại</h2>
        {active && <p className={`text-sm ${tone.detail}`}>{`${KIND[active.kind]} · phiên #${active.id}`}</p>}
      </div>
      <div className="flex items-start gap-4">
        <Icon size={44} strokeWidth={1.75} aria-hidden="true" className={`shrink-0 ${s ? tone.title : "text-muted"}`} />
        <div className="flex min-w-0 flex-col gap-2">
          <p className={`text-[30px] leading-9 font-semibold tracking-tight md:text-[40px] md:leading-[48px] ${tone.title}`}>
            {s ? s.label : "Không có phiên nào đang chạy"}
            {isLatchedNote(live) && <span className="text-lg font-medium"> (đã chốt)</span>}
          </p>
          {rest.length > 0 && <p className="flex flex-wrap gap-2">{rest.map((k) => <LevelPill key={k} level={k} />)}</p>}
          {!s && <p className="text-base text-muted">Bắt đầu giám sát camera hoặc kiểm thử một video để xem mức cảnh báo ở đây.</p>}
        </div>
      </div>
      <p className={`flex items-center gap-2 text-base ${tone.detail}`}>
        <BellRing size={18} aria-hidden="true" className="shrink-0" />
        <span className="tnum">{lastAlertText(lastAlertTs, at)}</span>
      </p>
      <div className="mt-auto flex flex-wrap gap-2">
        {go.map(({ href, label, icon: I }, i) => (
          <a
            key={href}
            href={href}
            className={solid ? (i === 0 ? ON_SOLID.primary : ON_SOLID.secondary) : i === 0 ? BTN_PRIMARY : BTN_SECONDARY}
          >
            <I size={16} aria-hidden="true" />
            {label}
          </a>
        ))}
      </div>
    </section>
  );
}
