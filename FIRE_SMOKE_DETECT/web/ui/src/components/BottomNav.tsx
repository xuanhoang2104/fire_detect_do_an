import type { Tab } from "../hooks/useHashTab";
import { NAV, tabHref } from "./nav";

/** Phone navigation (< 768px): four icon + short-label targets, each at least 44px tall. */
export function BottomNav({ tab }: { tab: Tab }) {
  return (
    <nav
      aria-label="Điều hướng chính"
      className="sticky bottom-0 z-20 bg-sidebar pb-[env(safe-area-inset-bottom)] text-sidebar-ink [--focus-ring:var(--sidebar-ink)] md:hidden"
    >
      <ul className="grid grid-cols-4">
        {NAV.map(({ id, short, icon: Icon }) => {
          const current = id === tab;
          return (
            <li key={id}>
              <a
                href={tabHref(id)}
                aria-current={current ? "page" : undefined}
                className={`flex min-h-16 flex-col items-center justify-center gap-0.5 text-xs ${
                  current ? "font-semibold" : ""
                }`}
              >
                <span
                  className={`flex h-8 w-14 items-center justify-center rounded-full ${
                    current ? "bg-sidebar-pill text-sidebar-pill-icon shadow-card" : "text-sidebar-icon"
                  }`}
                >
                  <Icon size={20} aria-hidden="true" />
                </span>
                {short}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
