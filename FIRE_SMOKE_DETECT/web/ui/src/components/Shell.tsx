import type { ReactNode } from "react";
import type { StatusResponse } from "../api/types";
import type { Tab } from "../hooks/useHashTab";
import type { Theme } from "../hooks/useTheme";
import { BottomNav } from "./BottomNav";
import { Sidebar } from "./Sidebar";
import { StatusBar, type Alarm } from "./StatusBar";

interface Props {
  tab: Tab;
  theme: Theme;
  setTheme: (t: Theme) => void;
  statusResp: StatusResponse | null;
  offline: boolean;
  alarm: Alarm;
  alarmActive: boolean;
  children: ReactNode;
}

/** Brand sidebar (≥ 768px) or bottom nav (< 768px) around a sticky status line and the current view. */
export function Shell({ tab, theme, setTheme, statusResp, offline, alarm, alarmActive, children }: Props) {
  return (
    <div className="flex min-h-dvh bg-ground text-ink">
      <a
        href="#main"
        onClick={(e) => {
          // Focus the content without touching the hash, which carries the current tab.
          e.preventDefault();
          document.getElementById("main")?.focus();
        }}
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:border focus:border-line focus:bg-surface focus:px-4 focus:py-2 focus:text-sm focus:text-ink"
      >
        Bỏ qua tới nội dung
      </a>
      <Sidebar tab={tab} theme={theme} setTheme={setTheme} />
      <div className="flex min-w-0 flex-1 flex-col">
        <StatusBar
          statusResp={statusResp}
          offline={offline}
          alarm={alarm}
          alarmActive={alarmActive}
          theme={theme}
          setTheme={setTheme}
        />
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 pt-2 pb-6 focus:outline-none md:px-8 md:pb-8">
          {children}
        </main>
        <BottomNav tab={tab} />
      </div>
    </div>
  );
}
