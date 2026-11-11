import { useState } from "react";
import { Monitor, Moon, PanelLeftClose, PanelLeftOpen, Sun } from "lucide-react";
import type { Tab } from "../hooks/useHashTab";
import type { Theme } from "../hooks/useTheme";
import { NAV, tabHref } from "./nav";

const KEY = "fw.sidebar";

const THEMES: Record<Theme, { next: Theme; label: string; icon: typeof Sun }> = {
  system: { next: "light", label: "Theo hệ thống", icon: Monitor },
  light: { next: "dark", label: "Sáng", icon: Sun },
  dark: { next: "system", label: "Tối", icon: Moon },
};

/** Cycles system → light → dark. `compact` = icon only (collapsed sidebar, mobile status bar). */
export function ThemeButton({ theme, setTheme, compact = false, className = "" }: {
  theme: Theme; setTheme: (t: Theme) => void; compact?: boolean; className?: string;
}) {
  const t = THEMES[theme];
  const Icon = t.icon;
  return (
    <button
      type="button"
      onClick={() => setTheme(t.next)}
      aria-label={`Giao diện: ${t.label}, bấm để đổi`}
      title={`Giao diện: ${t.label}`}
      className={`flex h-11 items-center gap-3 rounded-md text-sm text-muted hover:bg-sunken hover:text-ink md:h-10 ${
        compact ? "w-11 justify-center md:w-10" : "w-full px-3"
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
      className={`sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-line bg-surface px-3 md:flex ${
        collapsed ? "w-16" : "w-60"
      }`}
    >
      <div className={`flex h-14 items-center gap-2.5 ${collapsed ? "justify-center" : "px-3"}`}>
        <span className="size-3 shrink-0 rounded-full bg-brand" aria-hidden="true" />
        <span className={collapsed ? "sr-only" : "text-base font-semibold text-ink"}>FireWatch</span>
      </div>

      <nav aria-label="Điều hướng chính" className="flex-1 pt-2">
        <ul className="flex flex-col gap-1">
          {NAV.map(({ id, label, icon: Icon }) => {
            const current = id === tab;
            return (
              <li key={id}>
                <a
                  href={tabHref(id)}
                  aria-current={current ? "page" : undefined}
                  title={collapsed ? label : undefined}
                  className={`flex h-10 items-center gap-3 rounded-md text-sm ${collapsed ? "justify-center" : "px-3"} ${
                    current ? "bg-brand-soft font-medium text-ink" : "text-muted hover:bg-sunken hover:text-ink"
                  }`}
                >
                  <Icon size={18} aria-hidden="true" className={`shrink-0 ${current ? "text-brand-strong" : ""}`} />
                  <span className={collapsed ? "sr-only" : ""}>{label}</span>
                </a>
              </li>
            );
          })}
        </ul>
      </nav>

      <div className={`flex flex-col gap-1 border-t border-line py-3 ${collapsed ? "items-center" : ""}`}>
        <ThemeButton theme={theme} setTheme={setTheme} compact={collapsed} />
        <button
          type="button"
          onClick={toggle}
          aria-label={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
          title={collapsed ? "Mở rộng thanh bên" : undefined}
          className={`flex h-10 items-center gap-3 rounded-md text-sm text-muted hover:bg-sunken hover:text-ink ${
            collapsed ? "w-10 justify-center" : "w-full px-3"
          }`}
        >
          <ToggleIcon size={18} aria-hidden="true" className="shrink-0" />
          {!collapsed && <span>Thu gọn</span>}
        </button>
      </div>
    </aside>
  );
}
