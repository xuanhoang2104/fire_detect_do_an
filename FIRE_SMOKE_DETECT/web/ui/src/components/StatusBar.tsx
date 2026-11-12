import { Volume2, VolumeX, WifiOff } from "lucide-react";
import type { StatusResponse } from "../api/types";
import { LevelPill } from "../alert/LevelPill";
import { displayLevels } from "../alert/levels";
import type { AlarmControl } from "../hooks/useAlarm";
import type { Theme } from "../hooks/useTheme";
import { ThemeButton } from "./Sidebar";

export type Alarm = AlarmControl;

interface Props {
  statusResp: StatusResponse | null;
  offline: boolean;
  alarm: Alarm;
  /** The alarm condition holds (danger or latched) for the running session. */
  alarmActive: boolean;
  theme: Theme;
  setTheme: (t: Theme) => void;
}

const KIND = { live: "Trực tiếp", video: "Video" } as const;

function telegramText(v: string | null | undefined): string | null {
  if (v == null) return null;
  return v === "on" ? "Telegram: bật" : "Telegram: lỗi gửi";
}

const BTN = "inline-flex h-11 shrink-0 items-center gap-2 rounded-lg px-3 text-sm active:brightness-90 md:h-10";
const SECONDARY = `${BTN} border border-line bg-surface text-ink hover:bg-sunken`;

function SoundButton({ alarm, alarmActive }: { alarm: Alarm; alarmActive: boolean }) {
  if (!alarm.enabled) {
    // While an alarm is waiting to be heard this is the one action that matters: make it primary.
    return (
      <button
        type="button"
        onClick={alarm.enable}
        className={alarmActive ? `${BTN} bg-brand font-medium text-brand-ink hover:brightness-95` : SECONDARY}
      >
        <Volume2 size={16} aria-hidden="true" />
        Bật âm báo
      </button>
    );
  }
  if (!alarmActive) {
    return (
      <button type="button" onClick={alarm.mute} className={`${SECONDARY} text-muted`}>
        <VolumeX size={16} aria-hidden="true" />
        Tắt âm báo
      </button>
    );
  }
  // "Tắt tiếng" silences this episode only; the next danger rings again.
  return alarm.silenced ? (
    <button type="button" onClick={alarm.enable} className={`${SECONDARY} font-medium`}>
      <Volume2 size={16} aria-hidden="true" />
      Bật lại tiếng
    </button>
  ) : (
    <button type="button" onClick={alarm.silence} className={`${SECONDARY} font-medium`}>
      <VolumeX size={16} aria-hidden="true" />
      Tắt tiếng
    </button>
  );
}

/**
 * Top of the content area on every tab: current level of the running session, source, Telegram, sound.
 * No bar of its own: it sits on the page ground, aligned with the content, as the first line of the page header.
 */
export function StatusBar({ statusResp, offline, alarm, alarmActive, theme, setTheme }: Props) {
  const active = statusResp?.active ?? null;
  const status = statusResp?.status ?? null;
  const telegram = active ? telegramText(status?.telegram) : null;

  // Phones: levels + controls on the first row, run details on a full-width second row.
  // From md up: levels, details, then controls at the far right.
  return (
    <header className="sticky top-0 z-20 bg-ground">
      <div className="mx-auto flex min-h-16 w-full max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 md:flex-nowrap md:px-8">
        {active ? (
          <span className="flex min-w-0 flex-1 basis-0 flex-wrap items-center gap-2 md:flex-none md:basis-auto">
            {displayLevels(status, { offline }).map((k) => <LevelPill key={k} level={k} />)}
          </span>
        ) : (
          <span className="min-w-0 flex-1 text-sm text-muted md:flex-none">
            {statusResp ? "Không có phiên nào đang chạy" : offline ? "Chưa có dữ liệu trạng thái" : "Đang tải trạng thái…"}
          </span>
        )}
        <div className="ml-auto flex shrink-0 items-center gap-2 md:order-last">
          <SoundButton alarm={alarm} alarmActive={alarmActive} />
          <ThemeButton theme={theme} setTheme={setTheme} compact className="md:hidden" />
        </div>
        {active && (
          <div className="flex w-full min-w-0 flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted md:w-auto md:flex-1 md:flex-nowrap">
            {/* Grows and shrinks from its content width: the source truncates, Telegram wraps below when short of room. */}
            <span className="flex min-w-0 flex-auto items-center gap-1.5">
              <span className="tnum font-medium text-ink">#{active.id}</span>
              <span aria-hidden="true">·</span>
              <span className="whitespace-nowrap">{KIND[active.kind]}</span>
              <span aria-hidden="true">·</span>
              <span className="min-w-0 truncate" title={active.source}>{active.source}</span>
            </span>
            {telegram && (
              <span className="whitespace-nowrap" title={status?.telegram ?? undefined}>{telegram}</span>
            )}
          </div>
        )}
      </div>
      <div role="status">
        {offline && (
          <div className="mx-auto w-full max-w-7xl px-4 pb-2 md:px-8">
            <p className="flex items-center gap-2 rounded-xl border border-dashed border-neutral bg-sunken px-4 py-2 text-sm text-ink">
              <WifiOff size={16} aria-hidden="true" className="shrink-0 text-muted" />
              Mất kết nối máy chủ, đang thử lại…
            </p>
          </div>
        )}
      </div>
    </header>
  );
}
