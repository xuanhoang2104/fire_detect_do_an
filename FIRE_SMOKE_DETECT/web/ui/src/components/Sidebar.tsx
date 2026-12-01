import { useState } from "react";
import { Monitor, Moon, PanelLeftClose, PanelLeftOpen, ScanEye, Sun } from "lucide-react";
import type { Tab } from "../hooks/useHashTab";
import type { Theme } from "../hooks/useTheme";
import { NAV, tabHref } from "./nav";

const KEY = "fw.sidebar";

/** An item on the brand sidebar that is not the current page. */
const SIDE_ITEM = "text-sidebar-ink hover:bg-sidebar-hover [&>svg]:text-sidebar-icon";

const THEMES: Record<Theme, { next: Theme; label: string; icon: typeof Sun }> = {
  system: { next: "light", label: "Theo hệ thống", icon: Monitor },
  light: { next: "dark", label: "Sáng", icon: Sun },
  dark: { next: "system", label: "Tối", icon: Moon },
};

/** Cycles system → light → dark. `compact` = icon only (collapsed sidebar, mobile status bar). */
export function ThemeButton({ theme, setTheme, compact = false, onSidebar = false, className = "" }: {
  theme: Theme; setTheme: (t: Theme) => void; compact?: boolean; onSidebar?: boolean; className?: string;
}) {
  const t = THEMES[theme];
  const Icon = t.icon;
  return (
    <button
      type="button"
      onClick={() => setTheme(t.next)}
      aria-label={`Giao diện: ${t.label}, bấm để đổi`}
      title={`Giao diện: ${t.label}`}
      className={`flex h-11 items-center gap-3 text-sm ${
        onSidebar ? `rounded-xl ${SIDE_ITEM}` : "rounded-lg text-muted hover:bg-sunken hover:text-ink md:h-10"
      } ${
        compact ? `w-11 justify-center ${onSidebar ? "" : "md:w-10"}` : "w-full px-3"
      } ${className}`}
    >
      <Icon size={18} aria-hidden="true" className="shrink-0" />
      {!compact && <span>{t.label}</span>}
    </button>
  );
}

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(KEY) === "collapsed";
  } catch {
    return false;
  }
}

export function Sidebar({ tab, theme, setTheme }: { tab: Tab; theme: Theme; setTheme: (t: Theme) => void }) {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const toggle = () => {
    const next = !collapsed;
    setCollapsed(next);
    try {
      localStorage.setItem(KEY, next ? "collapsed" : "expanded");
    } catch {
      // not persisted
    }
  };
  const ToggleIcon = collapsed ? PanelLeftOpen : PanelLeftClose;

  return (
    <aside
      className={`sticky top-0 hidden h-dvh shrink-0 flex-col bg-sidebar px-3 text-sidebar-ink [--focus-ring:var(--sidebar-ink)] md:flex ${
        collapsed ? "w-[4.5rem]" : "w-64"
      }`}
    >
      <div className={`flex h-[4.5rem] items-center gap-3 ${collapsed ? "justify-center" : "px-2"}`}>
        <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-white text-[#1A1D21]" aria-hidden="true">
          <ScanEye size={22} strokeWidth={2} />
        </span>
        <span className={collapsed ? "sr-only" : "text-lg font-semibold tracking-tight"}>FireWatch</span>
      </div>

      <nav aria-label="Điều hướng chính" className="flex-1 pt-3">
        <ul className="flex flex-col gap-1.5">
          {NAV.map(({ id, label, icon: Icon }) => {
            const current = id === tab;
            return (
              <li key={id}>
                <a
                  href={tabHref(id)}
                  aria-current={current ? "page" : undefined}
                  title={collapsed ? label : undefined}
                  className={`flex h-11 items-center gap-3 rounded-xl text-base ${collapsed ? "justify-center" : "px-3"} ${
                    current
                      ? "bg-sidebar-pill font-semibold text-sidebar-pill-ink shadow-card [&>svg]:text-sidebar-pill-icon"
                      : SIDE_ITEM
                  }`}
                >
                  <Icon size={20} aria-hidden="true" className="shrink-0" />
                  <span className={collapsed ? "sr-only" : ""}>{label}</span>
                </a>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className={`flex flex-col gap-1 border-t border-sidebar-ink/15 py-3 ${collapsed ? "items-center" : ""}`}>
        <ThemeButton theme={theme} setTheme={setTheme} compact={collapsed} onSidebar />
        <button
          type="button"
          onClick={toggle}
          aria-label={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
          title={collapsed ? "Mở rộng thanh bên" : undefined}
          className={`flex h-11 items-center gap-3 rounded-xl text-sm ${SIDE_ITEM} ${
            collapsed ? "w-11 justify-center" : "w-full px-3"
          }`}
        >
          <ToggleIcon size={18} aria-hidden="true" className="shrink-0" />
          {!collapsed && <span>Thu gọn</span>}
        </button>
      </div>
    </aside>
  );
}
